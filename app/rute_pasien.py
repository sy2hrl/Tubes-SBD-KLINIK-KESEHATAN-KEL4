"""CRUD tabel pasien. KTP dan telepon disimpan terenkripsi (AES) di database; kunci dari variabel lingkungan."""
import re
import uuid
from datetime import date, datetime

import pymysql
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from basisdata import awalan_like, eksekusi, satu, semua, transaksi, ukur
from keamanan import catat, peran_wajib

bp = Blueprint("pasien", __name__, url_prefix="/pasien")
PER_HALAMAN = 20
LIHAT_PENUH = ("admin", "kasir")        # peran yang boleh melihat KTP dan telepon utuh
JENIS_KELAMIN = ("Laki-laki", "Perempuan")
GOL_DARAH = ("A", "B", "AB", "O")


def _halaman():
    h = request.args.get("hal", "1")
    return max(1, min(int(h), 500)) if h.isdigit() else 1


def _topeng(teks, depan=4, belakang=4):
    if not teks:
        return "-"
    if len(teks) <= depan + belakang:
        return "*" * len(teks)
    return teks[:depan] + "*" * (len(teks) - depan - belakang) + teks[-belakang:]


def _validasi(form, baru):
    d, galat = {}, []
    d["nama"] = form.get("nama_pasien", "").strip()
    if not 3 <= len(d["nama"]) <= 100:
        galat.append("Nama harus 3-100 karakter.")
    try:
        d["lahir"] = datetime.strptime(form.get("tanggal_lahir", ""), "%Y-%m-%d").date()
        if not date(1900, 1, 1) <= d["lahir"] <= date.today():
            raise ValueError
    except ValueError:
        galat.append("Tanggal lahir tidak valid.")
    d["jk"] = form.get("jenis_kelamin", "")
    if d["jk"] not in JENIS_KELAMIN:
        galat.append("Pilih jenis kelamin.")
    d["alamat"] = form.get("alamat_lengkap", "").strip()
    if not 5 <= len(d["alamat"]) <= 255:
        galat.append("Alamat harus 5-255 karakter.")
    d["kota"] = form.get("kota_domisili", "").strip()
    if not 2 <= len(d["kota"]) <= 60:
        galat.append("Kota harus 2-60 karakter.")
    d["gol"] = form.get("golongan_darah", "")
    if d["gol"] not in GOL_DARAH:
        galat.append("Pilih golongan darah.")
    d["telepon"] = form.get("nomor_telepon", "").strip()
    if not re.fullmatch(r"08\d{8,12}", d["telepon"]):
        galat.append("Nomor telepon harus diawali 08 dan 10-14 digit.")
    d["ktp"] = form.get("nomor_ktp", "").strip()
    if baru and not re.fullmatch(r"\d{16}", d["ktp"]):
        galat.append("Nomor KTP harus 16 digit angka.")
    return d, galat


@bp.route("/")
@peran_wajib("admin", "dokter", "kasir")
def daftar():
    q = request.args.get("q", "").strip()[:60]
    hal = _halaman()
    if not q:
        sql, par = "FROM pasien", []
    elif q.upper().startswith("KP-"):
        sql, par = "FROM pasien WHERE nomor_kartu_pasien = %s", [q.upper()]
    else:
        sql, par = "FROM pasien WHERE nama_pasien LIKE %s", [awalan_like(q)]
    baris, ms = ukur(semua,
                     "SELECT id_pasien, nomor_kartu_pasien, nama_pasien, jenis_kelamin, tanggal_lahir, kota_domisili "
                     + sql + " ORDER BY id_pasien DESC LIMIT %s OFFSET %s",
                     par + [PER_HALAMAN + 1, (hal - 1) * PER_HALAMAN])
    return render_template("pasien_daftar.html", baris=baris[:PER_HALAMAN], ada_berikut=len(baris) > PER_HALAMAN,
                           q=q, hal=hal, ms=ms)


@bp.route("/<int:id_pasien>")
@peran_wajib("admin", "dokter", "kasir")
def detail(id_pasien):
    kunci = current_app.config["KUNCI_ENKRIPSI"]
    p = satu("SELECT *, AES_DECRYPT(nomor_ktp_terenkripsi, %s) AS ktp, AES_DECRYPT(nomor_telepon_terenkripsi, %s) AS telp "
             "FROM pasien WHERE id_pasien = %s", (kunci, kunci, id_pasien))
    if p is None:
        abort(404)
    ktp = p["ktp"].decode("utf-8") if p["ktp"] else None
    telp = p["telp"].decode("utf-8") if p["telp"] else None
    penuh = session["peran"] in LIHAT_PENUH
    kunjungan = semua("SELECT r.id_rekam_medis, r.tanggal_kunjungan, r.status_rekam_medis, g.nama_diagnosa, d.nama_dokter "
                      "FROM rekam_medis r JOIN diagnosa g ON g.id_diagnosa = r.id_diagnosa "
                      "JOIN dokter d ON d.id_dokter = r.id_dokter "
                      "WHERE r.id_pasien = %s ORDER BY r.id_rekam_medis DESC LIMIT 10", (id_pasien,))
    total = satu("SELECT COUNT(*) AS n FROM rekam_medis WHERE id_pasien = %s", (id_pasien,))["n"]
    return render_template("pasien_detail.html", p=p, ktp=ktp if penuh else _topeng(ktp),
                           telp=telp if penuh else _topeng(telp, 4, 2), kunjungan=kunjungan, total=total, penuh=penuh)


@bp.route("/baru", methods=["GET", "POST"])
@peran_wajib("admin", "kasir")
def baru():
    if request.method == "POST":
        d, galat = _validasi(request.form, baru=True)
        if not galat:
            kunci = current_app.config["KUNCI_ENKRIPSI"]
            try:
                with transaksi() as c:
                    sementara = "TMP-" + uuid.uuid4().hex[:12]
                    c.execute("INSERT INTO pasien (nomor_kartu_pasien, nomor_ktp_terenkripsi, nomor_ktp_hash, nama_pasien, "
                              "tanggal_lahir, jenis_kelamin, alamat_lengkap, kota_domisili, golongan_darah, "
                              "nomor_telepon_terenkripsi) "
                              "VALUES (%s, AES_ENCRYPT(%s, %s), SHA2(%s, 256), %s, %s, %s, %s, %s, %s, AES_ENCRYPT(%s, %s))",
                              (sementara, d["ktp"], kunci, d["ktp"], d["nama"], d["lahir"], d["jk"], d["alamat"],
                               d["kota"], d["gol"], d["telepon"], kunci))
                    id_baru = c.lastrowid
                    kartu = "KP-%d-%06d" % (date.today().year, id_baru)
                    c.execute("UPDATE pasien SET nomor_kartu_pasien = %s WHERE id_pasien = %s", (kartu, id_baru))
                    catat("pasien", "INSERT", id_baru, None, "kartu=%s;nama=%s" % (kartu, d["nama"]), kursor=c)
                flash("Pasien %s terdaftar dengan kartu %s." % (d["nama"], kartu), "ok")
                return redirect(url_for("pasien.detail", id_pasien=id_baru))
            except pymysql.err.IntegrityError as e:
                if e.args[0] == 1062:
                    galat.append("Nomor KTP ini sudah terdaftar sebagai pasien.")
                else:
                    raise
        for g in galat:
            flash(g, "galat")
    return render_template("pasien_form.html", judul="Pasien Baru", p=request.form, baru=True)


@bp.route("/<int:id_pasien>/ubah", methods=["GET", "POST"])
@peran_wajib("admin", "kasir")
def ubah(id_pasien):
    lama = satu("SELECT nama_pasien, tanggal_lahir, jenis_kelamin, alamat_lengkap, kota_domisili, golongan_darah "
                "FROM pasien WHERE id_pasien = %s", (id_pasien,))
    if lama is None:
        abort(404)
    if request.method == "POST":
        d, galat = _validasi(request.form, baru=False)
        if not galat:
            kunci = current_app.config["KUNCI_ENKRIPSI"]
            with transaksi() as c:
                c.execute("UPDATE pasien SET nama_pasien=%s, tanggal_lahir=%s, jenis_kelamin=%s, alamat_lengkap=%s, "
                          "kota_domisili=%s, golongan_darah=%s, nomor_telepon_terenkripsi=AES_ENCRYPT(%s, %s) "
                          "WHERE id_pasien=%s",
                          (d["nama"], d["lahir"], d["jk"], d["alamat"], d["kota"], d["gol"], d["telepon"], kunci, id_pasien))
                catat("pasien", "UPDATE", id_pasien, "nama=%s;kota=%s" % (lama["nama_pasien"], lama["kota_domisili"]),
                      "nama=%s;kota=%s" % (d["nama"], d["kota"]), kursor=c)
            flash("Data pasien diperbarui.", "ok")
            return redirect(url_for("pasien.detail", id_pasien=id_pasien))
        for g in galat:
            flash(g, "galat")
        isi = request.form
    else:
        kunci = current_app.config["KUNCI_ENKRIPSI"]
        telp = satu("SELECT AES_DECRYPT(nomor_telepon_terenkripsi, %s) AS t FROM pasien WHERE id_pasien = %s",
                    (kunci, id_pasien))["t"]
        isi = dict(nama_pasien=lama["nama_pasien"], tanggal_lahir=lama["tanggal_lahir"].isoformat(),
                   jenis_kelamin=lama["jenis_kelamin"], alamat_lengkap=lama["alamat_lengkap"],
                   kota_domisili=lama["kota_domisili"], golongan_darah=lama["golongan_darah"],
                   nomor_telepon=telp.decode("utf-8") if telp else "")
    return render_template("pasien_form.html", judul="Ubah Pasien", p=isi, baru=False, id_pasien=id_pasien)


@bp.route("/<int:id_pasien>/hapus", methods=["POST"])
@peran_wajib("admin")
def hapus(id_pasien):
    p = satu("SELECT nomor_kartu_pasien, nama_pasien FROM pasien WHERE id_pasien = %s", (id_pasien,))
    if p is None:
        abort(404)
    try:
        with transaksi() as c:
            c.execute("DELETE FROM pasien WHERE id_pasien = %s", (id_pasien,))
            catat("pasien", "DELETE", id_pasien, "kartu=%s;nama=%s" % (p["nomor_kartu_pasien"], p["nama_pasien"]),
                  None, kursor=c)
    except pymysql.err.IntegrityError as e:
        if e.args[0] in (1451, 1217):   # dilindungi FK RESTRICT (MySQL 8 memberi 1217 bila akun tak punya hak table-level)
            flash("Pasien tidak bisa dihapus karena sudah memiliki rekam medis (dilindungi foreign key).", "galat")
            return redirect(url_for("pasien.detail", id_pasien=id_pasien))
        raise
    flash("Pasien %s dihapus." % p["nama_pasien"], "ok")
    return redirect(url_for("pasien.daftar"))
