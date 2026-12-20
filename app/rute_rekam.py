"""Rekam medis: pencarian dengan pagination (tabel 5 juta baris), detail, dan transaksi pemeriksaan lengkap."""
import re
from datetime import datetime, timedelta
from decimal import Decimal

import pymysql
from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for

from basisdata import awalan_like, satu, semua, transaksi, ukur
from keamanan import peran_wajib

bp = Blueprint("rekam", __name__)
PER_HALAMAN = 20
MAKS_HALAMAN = 500          # OFFSET dalam sangat lambat di tabel besar; batasi, minta pengguna mempersempit filter
STATUS = ("menunggu", "selesai", "dibatalkan")
METODE = ("tunai", "transfer", "kartu", "asuransi")
MAKS_OBAT = 10


class GalatBisnis(Exception):
    """Pelanggaran aturan bisnis (misalnya stok kurang). Transaksi dibatalkan dan pesan ditampilkan."""


# ---------------------------------------------------------------- pencarian + pagination
@bp.route("/rekam")
@peran_wajib("admin", "dokter", "manajer")
def daftar():
    f = {k: request.args.get(k, "").strip()[:60] for k in ("kartu", "nama", "id_dokter", "kode_diagnosa", "status", "dari", "sampai")}
    hal = int(request.args["hal"]) if request.args.get("hal", "").isdigit() and int(request.args["hal"]) > 0 else 1
    if hal > MAKS_HALAMAN:
        hal = MAKS_HALAMAN
        flash("Halaman dibatasi sampai %d. Persempit pencarian dengan filter agar hasil yang dicari muncul lebih awal." % MAKS_HALAMAN, "info")

    where, par = [], []
    if session["peran"] == "dokter":                    # dokter hanya melihat pasien miliknya
        where.append("r.id_dokter = %s")
        par.append(session["id_dokter"])
        f["id_dokter"] = str(session["id_dokter"])
    elif f["id_dokter"]:
        if f["id_dokter"].isdigit():
            where.append("r.id_dokter = %s")
            par.append(int(f["id_dokter"]))
        else:
            flash("ID dokter harus angka.", "galat")
    if f["kartu"]:
        where.append("p.nomor_kartu_pasien = %s")
        par.append(f["kartu"].upper())
    if f["nama"]:
        where.append("p.nama_pasien LIKE %s")
        par.append(awalan_like(f["nama"]))
    if f["kode_diagnosa"]:
        where.append("g.kode_diagnosa = %s")
        par.append(f["kode_diagnosa"].upper())
    if f["status"] in STATUS:
        where.append("r.status_rekam_medis = %s")
        par.append(f["status"])
    try:
        # urai dulu, baru tambahkan ke WHERE (agar jumlah %s selalu sama dengan jumlah parameter)
        dari = datetime.strptime(f["dari"], "%Y-%m-%d") if f["dari"] else None
        sampai = datetime.strptime(f["sampai"], "%Y-%m-%d") + timedelta(days=1) if f["sampai"] else None
        if dari:
            where.append("r.tanggal_kunjungan >= %s")
            par.append(dari)
        if sampai:
            where.append("r.tanggal_kunjungan < %s")
            par.append(sampai)
    except ValueError:
        flash("Format tanggal tidak valid.", "galat")

    # Perbaikan Tahap 4: dengan filter tanggal, MySQL tetap memilih PRIMARY (urut ORDER BY id) dan membaca
    # ~5 juta baris. Hint ini membuatnya memakai idx_rekam_tanggal (5.927 ms -> 62 ms pada EXPLAIN ANALYZE).
    hint = ("/*+ SET_VAR(optimizer_switch='prefer_ordering_index=off') */ "
            if any("tanggal_kunjungan" in w for w in where) else "")
    sql = ("SELECT " + hint + "r.id_rekam_medis, r.tanggal_kunjungan, r.status_rekam_medis, p.nomor_kartu_pasien, p.nama_pasien, "
           "d.nama_dokter, g.kode_diagnosa, g.nama_diagnosa "
           "FROM rekam_medis r JOIN pasien p ON p.id_pasien = r.id_pasien "
           "JOIN dokter d ON d.id_dokter = r.id_dokter JOIN diagnosa g ON g.id_diagnosa = r.id_diagnosa"
           + (" WHERE " + " AND ".join(where) if where else "")
           + " ORDER BY r.id_rekam_medis DESC LIMIT %s OFFSET %s")
    baris, ms = ukur(semua, sql, par + [PER_HALAMAN + 1, (hal - 1) * PER_HALAMAN])
    return render_template("rekam_daftar.html", baris=baris[:PER_HALAMAN], ada_berikut=len(baris) > PER_HALAMAN,
                           f=f, hal=hal, ms=ms, status=STATUS, dokter_terkunci=session["peran"] == "dokter")


@bp.route("/rekam/<int:id_rekam>")
@peran_wajib("admin", "dokter", "manajer")
def detail(id_rekam):
    r = satu("SELECT r.*, p.id_pasien AS pid, p.nama_pasien, p.nomor_kartu_pasien, d.nama_dokter, s.nama_spesialisasi, "
             "g.kode_diagnosa, g.nama_diagnosa FROM rekam_medis r JOIN pasien p ON p.id_pasien = r.id_pasien "
             "JOIN dokter d ON d.id_dokter = r.id_dokter JOIN spesialisasi s ON s.id_spesialisasi = d.id_spesialisasi "
             "JOIN diagnosa g ON g.id_diagnosa = r.id_diagnosa WHERE r.id_rekam_medis = %s", (id_rekam,))
    if r is None:
        abort(404)
    if session["peran"] == "dokter" and r["id_dokter"] != session["id_dokter"]:
        abort(403)
    resep = satu("SELECT * FROM resep WHERE id_rekam_medis = %s", (id_rekam,))
    item = semua("SELECT o.kode_obat, o.nama_obat, o.satuan_obat, dr.jumlah_obat, dr.harga_satuan, dr.aturan_pakai "
                 "FROM detail_resep dr JOIN obat o ON o.id_obat = dr.id_obat WHERE dr.id_resep = %s",
                 (resep["id_resep"],)) if resep else []
    bayar = satu("SELECT b.*, u.nama_pengguna AS kasir FROM pembayaran b JOIN pengguna u ON u.id_pengguna = b.id_kasir "
                 "WHERE b.id_rekam_medis = %s", (id_rekam,))
    return render_template("rekam_detail.html", r=r, resep=resep, item=item, bayar=bayar)


# ---------------------------------------------------------------- API kecil untuk isian otomatis (JavaScript)
@bp.route("/api/diagnosa")
@peran_wajib("dokter")
def api_diagnosa():
    q = request.args.get("q", "").strip()[:40]
    if len(q) < 2:
        return jsonify([])
    hasil = semua("SELECT kode_diagnosa AS kode, nama_diagnosa AS nama FROM diagnosa "
                  "WHERE kode_diagnosa LIKE %s OR nama_diagnosa LIKE %s ORDER BY kode_diagnosa LIMIT 10",
                  (awalan_like(q.upper()), awalan_like(q)))
    return jsonify(hasil)


@bp.route("/api/obat")
@peran_wajib("dokter")
def api_obat():
    q = request.args.get("q", "").strip()[:40]
    if len(q) < 2:
        return jsonify([])
    hasil = semua("SELECT kode_obat AS kode, nama_obat AS nama, stok_obat AS stok, harga_obat AS harga FROM obat "
                  "WHERE kode_obat LIKE %s OR nama_obat LIKE %s ORDER BY nama_obat LIMIT 10",
                  (awalan_like(q.upper()), awalan_like(q)))
    for h in hasil:
        h["harga"] = float(h["harga"])
    return jsonify(hasil)


@bp.route("/api/pasien")
@peran_wajib("dokter")
def api_pasien():
    kartu = request.args.get("kartu", "").strip().upper()[:20]
    p = satu("SELECT nama_pasien, tanggal_lahir, jenis_kelamin FROM pasien WHERE nomor_kartu_pasien = %s", (kartu,))
    if p is None:
        return jsonify({"ada": False})
    return jsonify({"ada": True, "nama": p["nama_pasien"], "lahir": p["tanggal_lahir"].isoformat(), "jk": p["jenis_kelamin"]})


# ---------------------------------------------------------------- transaksi multi-tabel
def _baca_form(form):
    d, galat = {}, []
    d["kartu"] = form.get("nomor_kartu", "").strip().upper()
    d["diagnosa"] = form.get("kode_diagnosa", "").strip().upper()
    try:
        d["sistolik"], d["diastolik"], d["gula"] = (int(form.get(k, "")) for k in ("tekanan_sistolik", "tekanan_diastolik", "kadar_gula_darah"))
        if not (50 <= d["sistolik"] <= 300 and 30 <= d["diastolik"] <= 200 and d["sistolik"] > d["diastolik"]):
            galat.append("Tekanan darah di luar batas (sistolik 50-300, diastolik 30-200, sistolik harus lebih besar).")
        if not 20 <= d["gula"] <= 800:
            galat.append("Kadar gula darah harus 20-800.")
    except ValueError:
        galat.append("Tekanan darah dan gula darah harus angka.")
    d["keluhan"] = form.get("keluhan_pasien", "").strip()
    if not 3 <= len(d["keluhan"]) <= 255:
        galat.append("Keluhan 3-255 karakter.")
    d["catatan"] = form.get("catatan_dokter", "").strip()[:500] or None
    d["metode"] = form.get("metode_pembayaran", "")
    if d["metode"] not in METODE:
        galat.append("Pilih metode pembayaran.")
    if form.get("id_kasir", "").isdigit():
        d["id_kasir"] = int(form["id_kasir"])
    else:
        galat.append("Pilih kasir bertugas.")
    kode, jumlah, aturan = form.getlist("kode_obat"), form.getlist("jumlah_obat"), form.getlist("aturan_pakai")
    d["obat"], dipakai = [], set()
    for i, k in enumerate(kode):
        k = k.strip().upper()
        if not k:
            continue
        if k in dipakai:
            galat.append("Obat %s diisi dua kali." % k)
            continue
        dipakai.add(k)
        j = jumlah[i].strip() if i < len(jumlah) else ""
        a = (aturan[i].strip() if i < len(aturan) else "") or "3 x 1 sehari"
        if not (j.isdigit() and 1 <= int(j) <= 100):
            galat.append("Jumlah obat %s harus 1-100." % k)
            continue
        if len(a) > 100:
            galat.append("Aturan pakai %s maksimal 100 karakter." % k)
            continue
        d["obat"].append((k, int(j), a))
    if len(d["obat"]) > MAKS_OBAT:
        galat.append("Maksimal %d obat per resep." % MAKS_OBAT)
    return d, galat


def _simpan(d, id_dokter):
    """Satu transaksi: rekam_medis + resep + detail_resep + pengurangan stok + pembayaran. Gagal di mana pun -> ROLLBACK."""
    with transaksi() as c:
        c.execute("SELECT id_pasien FROM pasien WHERE nomor_kartu_pasien = %s", (d["kartu"],))
        pasien = c.fetchone()
        if not pasien:
            raise GalatBisnis("Nomor kartu pasien %s tidak ditemukan." % d["kartu"])
        c.execute("SELECT id_diagnosa FROM diagnosa WHERE kode_diagnosa = %s", (d["diagnosa"],))
        diag = c.fetchone()
        if not diag:
            raise GalatBisnis("Kode diagnosa %s tidak ditemukan." % d["diagnosa"])
        c.execute("SELECT tarif_konsultasi FROM dokter WHERE id_dokter = %s AND status_aktif = 'aktif'", (id_dokter,))
        dokter = c.fetchone()
        if not dokter:
            raise GalatBisnis("Akun dokter tidak aktif.")
        c.execute("SELECT id_pengguna FROM pengguna WHERE id_pengguna = %s AND peran_pengguna = 'kasir' AND status_aktif = 'aktif'",
                  (d["id_kasir"],))
        if not c.fetchone():
            raise GalatBisnis("Kasir bertugas tidak valid.")

        c.execute("INSERT INTO rekam_medis (id_pasien, id_dokter, id_diagnosa, tanggal_kunjungan, tekanan_sistolik, "
                  "tekanan_diastolik, kadar_gula_darah, keluhan_pasien, status_rekam_medis, catatan_dokter) "
                  "VALUES (%s, %s, %s, NOW(), %s, %s, %s, %s, 'selesai', %s)",
                  (pasien["id_pasien"], id_dokter, diag["id_diagnosa"], d["sistolik"], d["diastolik"], d["gula"],
                   d["keluhan"], d["catatan"]))
        id_rekam = c.lastrowid

        biaya_obat = Decimal(0)
        if d["obat"]:
            c.execute("INSERT INTO resep (id_rekam_medis, tanggal_resep, status_resep) VALUES (%s, CURDATE(), 'diterbitkan')",
                      (id_rekam,))
            id_resep = c.lastrowid
            # urut menurut kode agar dua dokter yang meresepkan obat sama tidak saling menunggu (cegah deadlock)
            for kode, jumlah, aturan in sorted(d["obat"]):
                c.execute("SELECT id_obat, nama_obat, stok_obat, harga_obat FROM obat WHERE kode_obat = %s FOR UPDATE", (kode,))
                o = c.fetchone()
                if not o:
                    raise GalatBisnis("Kode obat %s tidak ditemukan." % kode)
                if o["stok_obat"] < jumlah:
                    raise GalatBisnis("Stok %s tidak cukup (tersedia %d, diminta %d). Semua perubahan dibatalkan."
                                      % (o["nama_obat"], o["stok_obat"], jumlah))
                c.execute("UPDATE obat SET stok_obat = stok_obat - %s WHERE id_obat = %s", (jumlah, o["id_obat"]))
                c.execute("INSERT INTO detail_resep (id_resep, id_obat, jumlah_obat, harga_satuan, aturan_pakai) "
                          "VALUES (%s, %s, %s, %s, %s)", (id_resep, o["id_obat"], jumlah, o["harga_obat"], aturan))
                biaya_obat += o["harga_obat"] * jumlah

        total = dokter["tarif_konsultasi"] + biaya_obat
        c.execute("INSERT INTO pembayaran (id_rekam_medis, id_kasir, biaya_konsultasi, biaya_obat, total_tagihan, "
                  "metode_pembayaran, status_pembayaran, tanggal_pembayaran) VALUES (%s, %s, %s, %s, %s, %s, 'belum_lunas', NULL)",
                  (id_rekam, d["id_kasir"], dokter["tarif_konsultasi"], biaya_obat, total, d["metode"]))
        return id_rekam, total


@bp.route("/pemeriksaan/baru", methods=["GET", "POST"])
@peran_wajib("dokter")
def pemeriksaan_baru():
    kasir = semua("SELECT id_pengguna, nama_pengguna FROM pengguna WHERE peran_pengguna = 'kasir' AND status_aktif = 'aktif' "
                  "ORDER BY nama_pengguna")
    if request.method == "POST":
        d, galat = _baca_form(request.form)
        if not galat:
            for percobaan in (1, 2):
                try:
                    id_rekam, total = _simpan(d, session["id_dokter"])
                    flash("Pemeriksaan tersimpan. Total tagihan Rp %s." % "{:,.0f}".format(total).replace(",", "."), "ok")
                    return redirect(url_for("rekam.detail", id_rekam=id_rekam))
                except GalatBisnis as e:
                    galat.append(str(e))
                    break
                except pymysql.err.OperationalError as e:
                    if e.args[0] in (1213, 1205) and percobaan == 1:     # deadlock / lock wait timeout: ulangi sekali
                        continue
                    raise
        for g in galat:
            flash(g, "galat")
    return render_template("pemeriksaan_baru.html", kasir=kasir, f=request.form, metode=METODE, maks_obat=MAKS_OBAT)
