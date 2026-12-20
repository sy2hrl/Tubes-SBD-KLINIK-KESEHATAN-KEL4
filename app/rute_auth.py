"""Beranda publik, halaman login, dan keluar."""
import pymysql
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from basisdata import semua
from keamanan import alamat_aman, catat, coba_login, login_wajib

bp = Blueprint("auth", __name__)


def _layanan():
    """Spesialisasi + jumlah dokter aktif (tabel spesialisasi LEFT JOIN dokter).
    Kosong bila database belum menyala, agar halaman depan tetap tampil."""
    try:
        return semua("SELECT s.nama_spesialisasi, COUNT(d.id_dokter) AS jumlah_dokter FROM spesialisasi s "
                     "LEFT JOIN dokter d ON d.id_spesialisasi = s.id_spesialisasi AND d.status_aktif = 'aktif' "
                     "GROUP BY s.id_spesialisasi, s.nama_spesialisasi "
                     "ORDER BY jumlah_dokter DESC, s.nama_spesialisasi")
    except pymysql.err.MySQLError:
        return []


@bp.route("/beranda")
def beranda():
    if "id_pengguna" in session:
        return redirect(url_for("dasbor"))
    return render_template("beranda.html", layanan=_layanan())


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        nama = request.form.get("nama_pengguna", "").strip()[:50]
        sandi = request.form.get("kata_sandi", "")[:128]
        hasil, pengguna = coba_login(nama, sandi)
        if hasil == "ok":
            session.clear()                      # sesi baru setelah login (mencegah session fixation)
            session.permanent = True
            session.update(id_pengguna=pengguna["id_pengguna"], nama_pengguna=pengguna["nama_pengguna"],
                           peran=pengguna["peran_pengguna"], id_dokter=pengguna["id_dokter"])
            tujuan = request.args.get("next", "")
            return redirect(tujuan if alamat_aman(tujuan) else url_for("dasbor"))
        if hasil == "terkunci":
            flash("Terlalu banyak percobaan gagal. Akun dikunci sementara, coba lagi beberapa menit lagi.", "galat")
        else:
            flash("Nama pengguna atau kata sandi salah.", "galat")
    return render_template("login.html")


@bp.route("/keluar", methods=["POST"])
@login_wajib
def keluar():
    catat("pengguna", "LOGIN", session["id_pengguna"], "keluar", None)
    session.clear()
    flash("Anda sudah keluar.", "info")
    return redirect(url_for("auth.login"))
