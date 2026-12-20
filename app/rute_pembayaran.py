"""Daftar tagihan dan pelunasan (kasir)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from basisdata import semua, transaksi, ukur
from keamanan import peran_wajib

bp = Blueprint("pembayaran", __name__, url_prefix="/pembayaran")
PER_HALAMAN = 20
STATUS = ("belum_lunas", "lunas", "dibatalkan")


@bp.route("/")
@peran_wajib("admin", "kasir")
def daftar():
    status = request.args.get("status", "belum_lunas")
    if status not in STATUS:
        status = "belum_lunas"
    kartu = request.args.get("kartu", "").strip().upper()[:20]
    h = request.args.get("hal", "1")
    hal = max(1, min(int(h), 500)) if h.isdigit() else 1
    where, par = ["b.status_pembayaran = %s"], [status]
    if kartu:
        where.append("p.nomor_kartu_pasien = %s")
        par.append(kartu)
    baris, ms = ukur(semua,
                     "SELECT b.id_pembayaran, b.id_rekam_medis, b.total_tagihan, b.metode_pembayaran, b.status_pembayaran, "
                     "b.tanggal_pembayaran, r.tanggal_kunjungan, r.status_rekam_medis, p.nama_pasien, p.nomor_kartu_pasien, "
                     "u.nama_pengguna AS kasir FROM pembayaran b "
                     "JOIN rekam_medis r ON r.id_rekam_medis = b.id_rekam_medis JOIN pasien p ON p.id_pasien = r.id_pasien "
                     "JOIN pengguna u ON u.id_pengguna = b.id_kasir WHERE " + " AND ".join(where)
                     + " ORDER BY b.id_pembayaran DESC LIMIT %s OFFSET %s", par + [PER_HALAMAN + 1, (hal - 1) * PER_HALAMAN])
    return render_template("pembayaran_daftar.html", baris=baris[:PER_HALAMAN], ada_berikut=len(baris) > PER_HALAMAN,
                           status=status, kartu=kartu, hal=hal, ms=ms, semua_status=STATUS)


@bp.route("/<int:id_pembayaran>/lunas", methods=["POST"])
@peran_wajib("kasir")           # trigger di database juga menolak id_kasir yang bukan peran kasir
def lunas(id_pembayaran):
    with transaksi() as c:
        c.execute("SELECT b.status_pembayaran, r.status_rekam_medis FROM pembayaran b "
                  "JOIN rekam_medis r ON r.id_rekam_medis = b.id_rekam_medis WHERE b.id_pembayaran = %s FOR UPDATE",
                  (id_pembayaran,))
        b = c.fetchone()
        if b is None:
            abort(404)
        if b["status_pembayaran"] != "belum_lunas":
            flash("Tagihan ini sudah berstatus %s." % b["status_pembayaran"].replace("_", " "), "galat")
        elif b["status_rekam_medis"] != "selesai":
            flash("Tagihan hanya bisa dilunasi setelah pemeriksaan selesai.", "galat")
        else:
            # UPDATE ini memicu trigger audit pembayaran dan trigger validasi kasir
            c.execute("UPDATE pembayaran SET status_pembayaran = 'lunas', tanggal_pembayaran = NOW(), id_kasir = %s "
                      "WHERE id_pembayaran = %s", (session["id_pengguna"], id_pembayaran))
            flash("Tagihan #%d dilunasi." % id_pembayaran, "ok")
    return redirect(url_for("pembayaran.daftar"))
