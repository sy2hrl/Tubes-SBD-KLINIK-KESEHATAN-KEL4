#!/usr/bin/env python3
"""
muat.py : memuat CSV ke MySQL lalu menjalankan verifikasi (bukti Tahap 2).
Kunci enkripsi diambil dari variabel lingkungan KUNCI_ENKRIPSI (tidak ditulis ke file).

Windows (Laragon): python muat.py   (kunci enkripsi akan ditanyakan; atau isi dulu variabel KUNCI_ENKRIPSI)
Perintah mysql harus ada di PATH (terminal Laragon sudah otomatis), atau beri --mysql "C:\\laragon\\bin\\mysql\\...\\bin\\mysql.exe"
Kata sandi MySQL (bila ada): set MYSQL_PWD=kata_sandi
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--mysql", default="mysql")
ap.add_argument("--user", default="root")
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", default="3306")
ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "out"))
ap.add_argument("--socket", default="")
ap.add_argument("--lewati-verifikasi", action="store_true")
ap.add_argument("--audit-sampel", action="store_true", help="isi catatan_audit lewat trigger (audit_sampel.sql) lalu selesai")
ap.add_argument("--hanya-verifikasi", action="store_true", help="tidak memuat ulang data, hanya menjalankan verifikasi")
a = ap.parse_args()

a.hanya_verifikasi = a.hanya_verifikasi or a.audit_sampel
kunci = os.environ.get("KUNCI_ENKRIPSI")
if not kunci and not a.hanya_verifikasi:
    import getpass
    kunci = getpass.getpass("Masukkan kunci enkripsi kelompok (tidak terlihat saat diketik): ").strip()
if not kunci and not a.hanya_verifikasi:
    sys.exit("Kunci enkripsi tidak boleh kosong.")

# Cari mysql.exe Laragon otomatis bila perintah mysql tidak ada di PATH
import glob
import shutil
if a.mysql == "mysql" and not shutil.which("mysql"):
    ketemu = sorted(glob.glob(r"C:\laragon\bin\mysql\*\bin\mysql.exe"))
    if ketemu:
        a.mysql = ketemu[-1]
        print("Memakai", a.mysql)

folder = Path(__file__).resolve().parent
out = Path(a.out).resolve().as_posix()
if not a.hanya_verifikasi and not (Path(a.out) / "rekam_medis.csv").exists():
    sys.exit("File CSV belum ada. Jalankan dulu: python generate.py")


def jalankan(sql, nama_log):
    cmd = [a.mysql, "-u", a.user, "--local-infile=1", "--table", "--default-character-set=utf8mb4"]
    cmd += ["-S", a.socket] if a.socket else ["-h", a.host, "-P", a.port]
    t0 = time.time()
    p = subprocess.run(cmd, input=sql, capture_output=True, text=True, encoding="utf-8")
    teks = p.stdout + (("\n[PESAN]\n" + p.stderr) if p.stderr.strip() else "")
    teks += "\nDurasi langkah ini: %.1f detik (%.1f menit)\n" % (time.time() - t0, (time.time() - t0) / 60)
    (folder / nama_log).write_text(teks, encoding="utf-8")
    print(teks)
    if p.returncode != 0:
        sys.exit("mysql gagal (kode %d). Lihat pesan di atas." % p.returncode)


if not a.hanya_verifikasi:
    kunci_sql = kunci.replace("\\", "\\\\").replace("'", "\\'")
    muat = (folder / "load.sql").read_text(encoding="utf-8").replace("__OUT__", out)
    print("Memuat data ke MySQL ... (5 juta baris bisa memakan beberapa menit)")
    jalankan("SET @kunci = '%s';\n%s" % (kunci_sql, muat), "bukti_muat.txt")
if a.audit_sampel:
    print("Mengisi catatan_audit lewat trigger ...")
    jalankan((folder / "audit_sampel.sql").read_text(encoding="utf-8"), "bukti_audit.txt")
    sys.exit(0)
if not a.lewati_verifikasi:
    print("Menjalankan verifikasi ...")
    jalankan((folder / "verifikasi.sql").read_text(encoding="utf-8"), "bukti_verifikasi.txt")
print("Selesai. Bukti tersimpan di bukti_muat.txt dan bukti_verifikasi.txt")
