"""Koneksi MySQL dan fungsi bantu query.

Semua query memakai parameter (%s). Nilai dari pengguna tidak pernah disambung ke teks SQL.
"""
import os
import time
from contextlib import contextmanager

import pymysql
from flask import g, request, session
from pymysql.cursors import DictCursor


def muat_env():
    """Baca file .env (bila ada) ke variabel lingkungan. File .env tidak ikut Git."""
    lokasi = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(lokasi):
        return
    with open(lokasi, encoding="utf-8") as f:
        for baris in f:
            baris = baris.strip()
            if baris and not baris.startswith("#") and "=" in baris:
                kunci, nilai = baris.split("=", 1)
                os.environ.setdefault(kunci.strip(), nilai.strip())


def parameter_koneksi():
    p = dict(user=os.environ.get("DB_USER", "app_klinik"),
             password=os.environ.get("DB_PASSWORD", ""),
             database=os.environ.get("DB_NAME", "klinik_kesehatan"),
             charset="utf8mb4")
    if os.environ.get("DB_SOCKET"):
        p["unix_socket"] = os.environ["DB_SOCKET"]
    else:
        p["host"] = os.environ.get("DB_HOST", "127.0.0.1")
        p["port"] = int(os.environ.get("DB_PORT", "3306"))
    return p


def koneksi():
    """Satu koneksi per permintaan. Variabel sesi dipakai trigger audit di database."""
    if "db" not in g:
        g.db = pymysql.connect(**parameter_koneksi(), cursorclass=DictCursor, autocommit=True,
                               connect_timeout=5, read_timeout=300)
        with g.db.cursor() as c:
            c.execute("SET @id_pengguna_aktif = %s, @alamat_ip_aktif = %s",
                      (session.get("id_pengguna"), request.remote_addr))
    return g.db


def tutup_koneksi(_galat=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def semua(sql, params=()):
    with koneksi().cursor() as c:
        c.execute(sql, params)
        return c.fetchall()


def satu(sql, params=()):
    with koneksi().cursor() as c:
        c.execute(sql, params)
        return c.fetchone()


def eksekusi(sql, params=()):
    """Jalankan INSERT/UPDATE/DELETE. Mengembalikan (id_baru, jumlah_baris_terdampak)."""
    with koneksi().cursor() as c:
        n = c.execute(sql, params)
        return c.lastrowid, n


def ukur(fungsi, *args):
    """Jalankan fungsi dan kembalikan (hasil, milidetik)."""
    mulai = time.perf_counter()
    hasil = fungsi(*args)
    return hasil, round((time.perf_counter() - mulai) * 1000)


@contextmanager
def transaksi():
    """BEGIN ... COMMIT. Bila ada kesalahan apa pun, semua perubahan dibatalkan (ROLLBACK)."""
    db = koneksi()
    db.begin()
    kursor = db.cursor()
    try:
        yield kursor
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        kursor.close()


def awalan_like(teks):
    """Ubah teks menjadi pola LIKE 'teks%' dengan karakter khusus di-escape."""
    return teks.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
