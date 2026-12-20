#!/usr/bin/env python3
"""Persiapan sekali jalan untuk aplikasi:

1. Membuat akun MySQL non-root 'app_klinik' (hak terbatas: SELECT/INSERT/UPDATE/DELETE di database klinik_kesehatan).
2. Menulis file .env (kata sandi akun database dan SECRET_KEY acak). File ini tidak ikut Git.
3. Mengganti placeholder BELUM_DISET di tabel pengguna dengan hash bcrypt dari kata sandi acak, lalu menyimpan
   kata sandi itu di akun_demo.csv (tidak ikut Git; hapus setelah dibagikan ke anggota kelompok).

Contoh: python siapkan.py            (root MySQL tanpa kata sandi, seperti Laragon)
        python siapkan.py --reset-semua   (buat ulang kata sandi semua akun aplikasi)
"""
import argparse
import csv
import getpass
import os
import re
import secrets
import sys

import bcrypt
import pymysql

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=3306)
ap.add_argument("--socket", default=None)
ap.add_argument("--root-user", default="root")
ap.add_argument("--db", default="klinik_kesehatan")
ap.add_argument("--akun-db", default="app_klinik", help="nama akun MySQL untuk aplikasi")
ap.add_argument("--host-akun", default="localhost,127.0.0.1", help="daftar host asal akun, pisah koma (Docker: %%)")
ap.add_argument("--biaya", type=int, default=12, help="cost bcrypt (12 = standar)")
ap.add_argument("--reset-semua", action="store_true", help="ganti kata sandi semua akun, bukan hanya yang BELUM_DISET")
a = ap.parse_args()

if not re.fullmatch(r"[A-Za-z0-9_]{1,40}", a.db) or not re.fullmatch(r"[A-Za-z0-9_]{1,30}", a.akun_db):
    sys.exit("Nama database/akun hanya boleh huruf, angka, dan garis bawah.")

folder = os.path.dirname(os.path.abspath(__file__))
lokasi_env = os.path.join(folder, ".env")

# ---- baca .env lama (agar kata sandi akun database tidak berubah setiap dijalankan) ----
env = {}
if os.path.exists(lokasi_env):
    for baris in open(lokasi_env, encoding="utf-8"):
        if "=" in baris and not baris.lstrip().startswith("#"):
            k, v = baris.strip().split("=", 1)
            env[k.strip()] = v.strip()

kata_root = os.environ.get("DB_ROOT_PASSWORD")
if kata_root is None:
    kata_root = getpass.getpass("Kata sandi root MySQL (kosongkan bila tidak ada, lalu Enter): ")
try:
    param = dict(user=a.root_user, password=kata_root, charset="utf8mb4", autocommit=True)
    if a.socket:
        param["unix_socket"] = a.socket
    else:
        param.update(host=a.host, port=a.port)
    root = pymysql.connect(**param)
except pymysql.err.OperationalError as e:
    sys.exit("Tidak bisa masuk sebagai %s: %s" % (a.root_user, e))

with root.cursor() as c:
    c.execute("SELECT VERSION()")
    versi = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = %s", (a.db,))
    if c.fetchone()[0] == 0:
        sys.exit("Database %s belum ada. Jalankan schema.sql dan muat data dulu." % a.db)
    mariadb = "MariaDB" in versi

    # ---- 1. akun database non-root ----
    kata_db = env.get("DB_PASSWORD") or secrets.token_urlsafe(24)
    for host in [h.strip() for h in a.host_akun.split(",") if h.strip()]:
        if mariadb:
            c.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (a.akun_db, host, kata_db))
            c.execute("ALTER USER %s@%s IDENTIFIED BY %s", (a.akun_db, host, kata_db))
        else:   # mysql_native_password agar PyMySQL tidak butuh pustaka cryptography
            c.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED WITH mysql_native_password BY %s", (a.akun_db, host, kata_db))
            c.execute("ALTER USER %s@%s IDENTIFIED WITH mysql_native_password BY %s", (a.akun_db, host, kata_db))
        c.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON `%s`.* TO %%s@%%s" % a.db, (a.akun_db, host))
    c.execute("FLUSH PRIVILEGES")
    print("Akun database '%s' siap (hak: SELECT, INSERT, UPDATE, DELETE pada %s)." % (a.akun_db, a.db))

    # ---- 2. .env ----
    env.setdefault("DB_HOST", a.host)
    env.setdefault("DB_PORT", str(a.port))
    env["DB_NAME"], env["DB_USER"], env["DB_PASSWORD"] = a.db, a.akun_db, kata_db
    env.setdefault("SECRET_KEY", secrets.token_hex(32))
    with open(lokasi_env, "w", encoding="utf-8") as f:
        f.write("# Dibuat oleh siapkan.py. JANGAN dimasukkan ke Git. Kunci enkripsi KTP sengaja tidak disimpan di sini.\n")
        for k, v in env.items():
            f.write("%s=%s\n" % (k, v))
    try:
        os.chmod(lokasi_env, 0o600)
    except OSError:
        pass
    print("File .env ditulis (kata sandi akun database dan SECRET_KEY).")

    # ---- 3. hash bcrypt akun aplikasi ----
    c.execute("USE `%s`" % a.db)
    kondisi = "" if a.reset_semua else "WHERE kata_sandi_hash = 'BELUM_DISET'"
    c.execute("SELECT id_pengguna, nama_pengguna, peran_pengguna FROM pengguna %s ORDER BY id_pengguna" % kondisi)
    akun = c.fetchall()
    abjad = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"
    hasil = []
    for id_pengguna, nama, peran in akun:
        sandi = "".join(secrets.choice(abjad) for _ in range(12))
        h = bcrypt.hashpw(sandi.encode(), bcrypt.gensalt(rounds=a.biaya)).decode()
        c.execute("UPDATE pengguna SET kata_sandi_hash = %s WHERE id_pengguna = %s", (h, id_pengguna))
        hasil.append((nama, peran, sandi))
    if hasil:
        berkas = os.path.join(folder, "akun_demo.csv")
        with open(berkas, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["nama_pengguna", "peran", "kata_sandi"])
            w.writerows(hasil)
        try:
            os.chmod(berkas, 0o600)
        except OSError:
            pass
        print("%d akun diberi hash bcrypt. Kata sandi awal ada di akun_demo.csv (tidak ikut Git)." % len(hasil))
    else:
        print("Semua akun sudah punya hash. Pakai --reset-semua bila ingin kata sandi baru.")
root.close()
print("Selesai. Jalankan aplikasi dengan: python app.py")
