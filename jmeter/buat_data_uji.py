#!/usr/bin/env python3
"""Tahap 4: membuat data uji CSV untuk JMeter (CSV Data Set Config) dari isi database.

Semua nilai diambil dari tabel besar (sampel acak rekam_medis), bukan satu nilai yang diulang-ulang.
Hasil di folder data/ :
  akun_admin.csv, akun_dokter.csv, akun_kasir.csv, akun_manajer.csv  (nama_pengguna,kata_sandi; dari app/akun_demo.csv)
  pencarian.csv   kombinasi filter rekam medis + nomor halaman (kartu, nama, kode_diagnosa, status, dari, sampai, hal)
  pemeriksaan.csv data form Pemeriksaan Baru (pasien, diagnosa, tanda vital, obat, kasir, metode bayar)
File akun_*.csv berisi kata sandi: TIDAK ikut Git (*.csv ada di .gitignore).

Jalankan dari folder jmeter:  ..\\app\\.venv\\Scripts\\python.exe buat_data_uji.py
"""
import csv
import os
import random
import sys
import time

import pymysql

FOLDER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(FOLDER, "..", "app")
DATA = os.path.join(FOLDER, "data")
random.seed(2026)                       # hasil bisa diulang (sama setiap dijalankan)

# ---- koneksi memakai akun aplikasi dari app/.env (bukan root) ----
env = {}
for baris in open(os.path.join(APP, ".env"), encoding="utf-8"):
    if "=" in baris and not baris.lstrip().startswith("#"):
        k, v = baris.strip().split("=", 1)
        env[k] = v
db = pymysql.connect(host=env.get("DB_HOST", "127.0.0.1"), port=int(env.get("DB_PORT", 3306)), user=env["DB_USER"],
                     password=env["DB_PASSWORD"], database=env.get("DB_NAME", "klinik_kesehatan"), charset="utf8mb4")
c = db.cursor()


def q(sql, par=()):
    c.execute(sql, par)
    return c.fetchall()


def tulis(nama, kepala, baris):
    with open(os.path.join(DATA, nama), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(kepala)
        w.writerows(baris)
    print("  %-18s %6d baris" % (nama, len(baris)))


os.makedirs(DATA, exist_ok=True)
mulai = time.time()
print("Membuat data uji dari database klinik_kesehatan ...")

# ---- 1. akun per peran (kata sandi dari akun_demo.csv buatan siapkan.py) ----
akun = list(csv.DictReader(open(os.path.join(APP, "akun_demo.csv"), encoding="utf-8")))
for peran in ("admin", "dokter", "kasir", "manajer"):
    tulis("akun_%s.csv" % peran, ["nama_pengguna", "kata_sandi"],
          [(a["nama_pengguna"], a["kata_sandi"]) for a in akun if a["peran"] == peran])

# ---- 2. sampel acak 3000 rekam medis dari tabel besar ----
maks = q("SELECT MAX(id_rekam_medis) FROM rekam_medis")[0][0]
acak = random.sample(range(1, maks + 1), 3000)
sampel = q("SELECT p.nomor_kartu_pasien, SUBSTRING_INDEX(p.nama_pasien, ' ', 1), g.kode_diagnosa, r.status_rekam_medis, "
           "DATE(r.tanggal_kunjungan) FROM rekam_medis r JOIN pasien p ON p.id_pasien = r.id_pasien "
           "JOIN diagnosa g ON g.id_diagnosa = r.id_diagnosa WHERE r.id_rekam_medis IN (%s)" % ",".join(map(str, acak)))
sampel = list(sampel)
random.shuffle(sampel)                  # hasil IN (...) terurut ID; diacak agar tahun/pasien bercampur

# ---- 3. pencarian.csv: 5 jenis pencarian yang biasa dilakukan petugas, halaman 1-5 ----
pencarian = []
for kartu, nama, kode, status, tgl in sampel:
    jenis = random.choices(["kartu", "diagnosa_status", "tanggal", "nama", "semua"], weights=[35, 25, 20, 10, 10])[0]
    b = dict(kartu="", nama="", kode_diagnosa="", status="", dari="", sampai="", hal=1)
    if jenis == "kartu":
        b["kartu"] = kartu
    elif jenis == "diagnosa_status":
        b.update(kode_diagnosa=kode, status=status, hal=random.randint(1, 5))
    elif jenis == "tanggal":
        b.update(dari=tgl.replace(day=1).isoformat(), sampai=tgl.isoformat(), hal=random.randint(1, 5))
    elif jenis == "nama":
        b["nama"] = nama
    else:
        b["hal"] = random.randint(1, 5)
    pencarian.append([b[k] for k in ("kartu", "nama", "kode_diagnosa", "status", "dari", "sampai", "hal")])
tulis("pencarian.csv", ["kartu", "nama", "kode_diagnosa", "status", "dari", "sampai", "hal"], pencarian)

# ---- 4. pemeriksaan.csv: transaksi tulis (rekam + resep + detail + stok + tagihan) ----
obat = [r[0] for r in q("SELECT kode_obat FROM obat WHERE stok_obat >= 500")]
kasir = [r[0] for r in q("SELECT id_pengguna FROM pengguna WHERE peran_pengguna = 'kasir'")]
metode = ["tunai", "transfer", "kartu", "asuransi"]
pemeriksaan = []
for kartu, _nama, kode, _s, _t in sampel[:1000]:
    sis = random.randint(105, 170)
    o1, o2 = random.sample(obat, 2)
    pemeriksaan.append([kartu, kode, sis, sis - random.randint(30, 50), random.randint(80, 220), "Uji beban JMeter",
                        o1, random.randint(1, 3), o2, random.randint(1, 3), random.choice(kasir), random.choice(metode)])
tulis("pemeriksaan.csv", ["nomor_kartu", "kode_diagnosa", "sistolik", "diastolik", "gula", "keluhan",
                          "obat1", "jumlah1", "obat2", "jumlah2", "id_kasir", "metode"], pemeriksaan)

print("Obat dengan stok >= 500 yang dipakai: %d jenis. Kasir: %d orang." % (len(obat), len(kasir)))
print("Selesai dalam %.1f detik." % (time.time() - mulai))
db.close()
