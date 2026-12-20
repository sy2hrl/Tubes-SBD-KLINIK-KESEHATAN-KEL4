"""Aplikasi Klinik Kesehatan (Flask + MySQL 8). Jalankan: python app.py"""
import getpass
import hashlib
import os
import time
import sys
from datetime import timedelta

import pymysql
from flask import Flask, redirect, render_template, request, session, url_for

import basisdata
from basisdata import semua, tutup_koneksi
from keamanan import periksa_csrf, token_csrf

basisdata.muat_env()

MENU = {
    "admin": [("dasbor", "Dasbor"), ("pasien.daftar", "Pasien"), ("obat.daftar", "Obat"),
              ("rekam.daftar", "Rekam Medis"), ("pembayaran.daftar", "Pembayaran"),
              ("laporan.halaman", "Laporan"), ("laporan.audit", "Jejak Audit")],
    "dokter": [("dasbor", "Dasbor"), ("pasien.daftar", "Pasien"), ("obat.daftar", "Obat"),
               ("rekam.daftar", "Rekam Medis Saya"), ("rekam.pemeriksaan_baru", "Pemeriksaan Baru")],
    "kasir": [("dasbor", "Dasbor"), ("pasien.daftar", "Pasien"), ("pembayaran.daftar", "Pembayaran")],
    "manajer": [("dasbor", "Dasbor"), ("rekam.daftar", "Rekam Medis"), ("laporan.halaman", "Laporan"),
                ("laporan.audit", "Jejak Audit")],
}


def rupiah(nilai):
    if nilai is None:
        return "-"
    return "Rp " + "{:,.0f}".format(nilai).replace(",", ".")


def tanggal(nilai, format="%d-%m-%Y"):
    return nilai.strftime(format) if nilai else "-"


SIMPAN_JUMLAH = 300          # detik; hasil disimpan sebentar agar dasbor tidak membebani database
_jumlah = {"waktu": 0.0, "baris": []}


def _jumlah_baris():
    """Perkiraan jumlah baris tiap tabel dari information_schema (instan walau tabel berjuta baris,
    tanpa COUNT(*) yang memindai seluruh tabel). Disimpan di memori selama SIMPAN_JUMLAH detik."""
    if time.time() - _jumlah["waktu"] > SIMPAN_JUMLAH:
        _jumlah["baris"] = semua("SELECT table_name AS tabel, table_rows AS baris FROM information_schema.tables "
                                 "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' ORDER BY table_rows DESC")
        _jumlah["waktu"] = time.time()
    return _jumlah["baris"]


def buat_app():
    from rute_auth import bp as bp_auth
    from rute_laporan import bp as bp_laporan
    from rute_obat import bp as bp_obat
    from rute_pasien import bp as bp_pasien
    from rute_pembayaran import bp as bp_pembayaran
    from rute_rekam import bp as bp_rekam

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or os.urandom(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=60),
        MAX_CONTENT_LENGTH=64 * 1024,
        KUNCI_ENKRIPSI=os.environ.get("KUNCI_ENKRIPSI", ""),
    )
    app.jinja_env.filters["rupiah"] = rupiah
    app.jinja_env.filters["tanggal"] = tanggal

    for bp in (bp_auth, bp_pasien, bp_obat, bp_rekam, bp_pembayaran, bp_laporan):
        app.register_blueprint(bp)
    if os.environ.get("DEMO_SQLI") == "1":       # halaman demo SQL Injection, mati secara bawaan
        from rute_demo import daftar_rentan, login_rentan
        app.view_functions["pasien.daftar"] = daftar_rentan
        app.view_functions["auth.login"] = login_rentan

    app.teardown_appcontext(tutup_koneksi)
    app.before_request(periksa_csrf)

    @app.after_request
    def header_keamanan(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'"
        resp.headers["Cache-Control"] = "no-store" if "id_pengguna" in session else resp.headers.get("Cache-Control", "")
        return resp

    @app.context_processor
    def konteks():
        def url_hal(n):
            a = request.args.to_dict()
            a["hal"] = n
            return url_for(request.endpoint, **(request.view_args or {}), **a)
        return dict(token_csrf=token_csrf, url_hal=url_hal, menu=MENU.get(session.get("peran"), []))

    @app.route("/")
    def dasbor():
        if "id_pengguna" not in session:            # pengunjung umum melihat beranda; petugas langsung ke dasbor
            return redirect(url_for("auth.beranda"))
        return render_template("dasbor.html", perkiraan=_jumlah_baris(), menit=SIMPAN_JUMLAH // 60)

    @app.errorhandler(400)
    def galat_400(_e):
        return render_template("galat.html", kode=400, judul="Permintaan tidak valid",
                               pesan="Formulir kedaluwarsa atau tidak sah. Muat ulang halaman lalu coba lagi."), 400

    @app.errorhandler(403)
    def galat_403(_e):
        return render_template("galat.html", kode=403, judul="Akses ditolak",
                               pesan="Peran Anda tidak diizinkan membuka halaman ini."), 403

    @app.errorhandler(404)
    def galat_404(_e):
        return render_template("galat.html", kode=404, judul="Halaman tidak ditemukan", pesan=""), 404

    @app.errorhandler(500)
    def galat_500(_e):
        return render_template("galat.html", kode=500, judul="Terjadi kesalahan di server",
                               pesan="Kesalahan sudah dicatat. Coba lagi atau hubungi admin."), 500

    return app


def periksa_kunci(kunci):
    """Pastikan kunci enkripsi benar: dekripsi KTP pasien pertama harus cocok dengan hash-nya."""
    sambungan = pymysql.connect(**basisdata.parameter_koneksi())
    try:
        with sambungan.cursor() as c:
            c.execute("SELECT AES_DECRYPT(nomor_ktp_terenkripsi, %s), nomor_ktp_hash FROM pasien ORDER BY id_pasien LIMIT 1",
                      (kunci,))
            baris = c.fetchone()
    finally:
        sambungan.close()
    return baris is None or (baris[0] is not None and hashlib.sha256(baris[0]).hexdigest() == baris[1])


if __name__ == "__main__":
    kunci = os.environ.get("KUNCI_ENKRIPSI")
    if not kunci:
        if not sys.stdin.isatty():
            sys.exit("Set variabel lingkungan KUNCI_ENKRIPSI sebelum menjalankan aplikasi.")
        kunci = getpass.getpass("Masukkan kunci enkripsi kelompok (tidak terlihat saat diketik): ").strip()
        os.environ["KUNCI_ENKRIPSI"] = kunci
    try:
        if not periksa_kunci(kunci):
            sys.exit("Kunci enkripsi SALAH: KTP pasien tidak bisa didekripsi. Pakai kunci yang sama dengan saat memuat data.")
    except pymysql.err.OperationalError as e:
        sys.exit("Tidak bisa terhubung ke MySQL: %s\nPastikan Laragon/MySQL berjalan dan jalankan 'python siapkan.py' dulu." % e)
    buat_app().run(host=os.environ.get("APP_HOST", "127.0.0.1"), port=int(os.environ.get("APP_PORT", "5000")),
                   debug=False)
