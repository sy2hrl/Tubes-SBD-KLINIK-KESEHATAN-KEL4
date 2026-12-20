"""Demo SQL Injection (Tahap 6 poin 8): pencarian pasien yang SENGAJA dibuat rentan.

Kalau DEMO_SQLI=1, fungsi ini menggantikan rute_pasien.daftar, sehingga seluruh website tampak sama
dan hanya pencarian pasien yang rentan. Hanya untuk laptop sendiri (127.0.0.1).
"""
from flask import flash, render_template, request

from basisdata import koneksi, ukur
from keamanan import peran_wajib
from rute_pasien import PER_HALAMAN, _halaman


def _jalankan(sql):
    with koneksi().cursor() as c:
        c.execute(sql)
        return c.fetchall()


@peran_wajib("admin", "dokter", "kasir")
def daftar_rentan():
    q = request.args.get("q", "")
    hal = _halaman()
    
    # RENTAN: ketikan pengguna (q) ditempel langsung ke perintah SQL
    if not q:
        sql = "FROM pasien"
    elif q.upper().startswith("KP-"):
        sql = "FROM pasien WHERE nomor_kartu_pasien = '" + q + "'"
    else:
        sql = "FROM pasien WHERE nama_pasien LIKE '" + q + "%'"
    sql = ("SELECT id_pasien, nomor_kartu_pasien, nama_pasien, jenis_kelamin, tanggal_lahir, kota_domisili "
           + sql + " ORDER BY id_pasien DESC LIMIT %d OFFSET %d" % (PER_HALAMAN + 1, (hal - 1) * PER_HALAMAN))
    baris, ms = ukur(_jalankan, sql)
    return render_template("pasien_daftar.html", baris=baris[:PER_HALAMAN], ada_berikut=len(baris) > PER_HALAMAN,
                           q=q, hal=hal, ms=ms)


# ---------------------------------------------------------------- login rentan (demo)
from flask import flash, redirect, session, url_for


def login_rentan():
    """Login versi RENTAN (gabung string) untuk demo SQL Injection. Hanya di mode demo, localhost.

    Versi aman ada di rute_auth.login (pakai %s + bcrypt.checkpw).
    """
    if request.method == "POST":
        nama = request.form.get("nama_pengguna", "")[:50]
        sandi = request.form.get("kata_sandi", "")[:128]
        # RENTAN: nama dan sandi ditempel langsung ke perintah SQL
        sql = ("SELECT id_pengguna, nama_pengguna, peran_pengguna, id_dokter FROM pengguna "
               "WHERE nama_pengguna = '" + nama + "' AND kata_sandi_hash = '" + sandi + "'")
        try:
            baris = _jalankan(sql)
        except Exception:
            flash("Nama pengguna atau kata sandi salah.", "galat")
            return render_template("login.html")
        if baris:
            p = baris[0]
            session.clear()
            session.permanent = True
            session.update(id_pengguna=p["id_pengguna"], nama_pengguna=p["nama_pengguna"],
                           peran=p["peran_pengguna"], id_dokter=p["id_dokter"])
            return redirect(url_for("dasbor"))
        flash("Nama pengguna atau kata sandi salah.", "galat")
    return render_template("login.html")
