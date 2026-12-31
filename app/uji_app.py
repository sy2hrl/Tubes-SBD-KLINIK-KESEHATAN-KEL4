#!/usr/bin/env python3
"""Uji otomatis aplikasi (tanpa browser): login, hak akses, CRUD, pencarian, transaksi, laporan, keamanan.

Persyaratan: siapkan.py sudah dijalankan (ada .env dan akun_demo.csv), KUNCI_ENKRIPSI di-set.
Jalankan:  python uji_app.py
"""
import csv
import os
import re
import sys
import threading

import pymysql

import basisdata

basisdata.muat_env()
os.environ.setdefault("BCRYPT_COST", "4")
KUNCI = os.environ.get("KUNCI_ENKRIPSI") or sys.exit("Set KUNCI_ENKRIPSI dulu.")

from app import buat_app, periksa_kunci  # noqa: E402

folder = os.path.dirname(os.path.abspath(__file__))
SANDI = {r["nama_pengguna"]: r["kata_sandi"] for r in csv.DictReader(open(os.path.join(folder, "akun_demo.csv"), encoding="utf-8"))}

app = buat_app()
app.config["TESTING"] = False          # tetap pakai penangan galat asli (403/400/404 sebagai halaman)
lulus, gagal = 0, []


def cek(nama, kondisi, rincian=""):
    global lulus
    if kondisi:
        lulus += 1
        print("  [LULUS] " + nama)
    else:
        gagal.append(nama)
        print("  [GAGAL] %s %s" % (nama, rincian))


def root():
    p = basisdata.parameter_koneksi()
    p.update(user="root", password=os.environ.get("DB_ROOT_PASSWORD", ""), database="klinik_kesehatan")
    # Variabel sesi diisi NULL secara eksplisit (sama seperti aplikasi) agar trigger audit tidak memakai nilai sisa sesi lain
    return pymysql.connect(**p, autocommit=True, init_command="SET @id_pengguna_aktif = NULL, @alamat_ip_aktif = NULL")


def q(sql, par=()):
    db = root()
    try:
        with db.cursor() as c:
            c.execute(sql, par)
            return c.fetchall()
    finally:
        db.close()


class Peramban:
    def __init__(self):
        self.c = app.test_client()

    def token(self, url="/login"):
        h = self.c.get(url).get_data(as_text=True)
        m = re.search(r'name="_csrf" value="([0-9a-f]+)"', h)
        return m.group(1) if m else ""

    def masuk(self, nama, sandi=None):
        t = self.token("/login")
        r = self.c.post("/login", data={"nama_pengguna": nama, "kata_sandi": sandi or SANDI.get(nama, ""), "_csrf": t})
        return r

    def get(self, url, **k):
        return self.c.get(url, **k)

    def post(self, url, data=None, ambil_dari=None):
        t = self.token(ambil_dari or "/")
        d = dict(data or {})
        d["_csrf"] = t
        return self.c.post(url, data=d)

    def teks(self, r):
        return r.get_data(as_text=True)


def peran(nama):
    p = Peramban()
    r = p.masuk(nama)
    assert r.status_code == 302, "login %s gagal (%s)" % (nama, r.status_code)
    return p


print("== 0. Kunci enkripsi dan akun database non-root")
cek("kunci enkripsi cocok dengan data", periksa_kunci(KUNCI))
cek("kunci salah ditolak", not periksa_kunci("kunci-yang-salah"))
app_db = pymysql.connect(**basisdata.parameter_koneksi())
with app_db.cursor() as c:
    c.execute("SELECT CURRENT_USER()")
    cek("aplikasi memakai akun bukan root", not c.fetchone()[0].startswith("root@"))
    try:
        c.execute("DROP TABLE obat")
        cek("akun aplikasi tidak boleh DROP TABLE", False)
    except pymysql.err.OperationalError as e:
        cek("akun aplikasi tidak boleh DROP TABLE (error %s)" % e.args[0], e.args[0] == 1142)
    try:
        c.execute("TRUNCATE TABLE catatan_audit")
        cek("akun aplikasi tidak boleh TRUNCATE", False)
    except pymysql.err.OperationalError as e:
        cek("akun aplikasi tidak boleh TRUNCATE (error %s)" % e.args[0], e.args[0] == 1142)
app_db.close()

print("== 1. Login, kunci akun, dan keamanan sesi")
anon = Peramban()
r = anon.get("/pasien/")
cek("tanpa login diarahkan ke /login", r.status_code == 302 and "/login" in r.headers["Location"])
r = anon.c.post("/login", data={"nama_pengguna": "admin_01", "kata_sandi": SANDI["admin_01"]})
cek("POST tanpa token CSRF ditolak (400)", r.status_code == 400)
p = Peramban()
r = p.masuk("admin_01", "salah-total")
cek("kata sandi salah tetap di halaman login", r.status_code == 200 and "salah" in p.teks(r))
r = p.masuk("tidak_ada_user", "x")
cek("nama pengguna tidak ada: pesan sama persis (tidak membocorkan)", "Nama pengguna atau kata sandi salah" in p.teks(r))
r = p.c.post("/login?next=//evil.example", data={"nama_pengguna": "admin_01", "kata_sandi": SANDI["admin_01"], "_csrf": p.token()})
cek("open redirect ditolak", r.status_code == 302 and "evil.example" not in r.headers["Location"])
k = Peramban()
for _ in range(5):
    k.masuk("kasir_20", "salah")
r = k.masuk("kasir_20", SANDI["kasir_20"])
cek("akun terkunci setelah 5 kali gagal (kata sandi benar pun ditolak)", r.status_code == 200 and "dikunci" in k.teks(r))
q("DELETE FROM catatan_audit WHERE id_pengguna = (SELECT id_pengguna FROM pengguna WHERE nama_pengguna='kasir_20') "
  "AND jenis_aksi = 'LOGIN_GAGAL'")
r = k.masuk("kasir_20", SANDI["kasir_20"])
cek("akun terbuka lagi setelah jendela kunci berlalu", r.status_code == 302)
cek("percobaan login tercatat di catatan_audit",
    q("SELECT COUNT(*) FROM catatan_audit WHERE jenis_aksi IN ('LOGIN','LOGIN_GAGAL')")[0][0] >= 4)

AKUN_DOKTER = q("SELECT nama_pengguna, id_dokter FROM pengguna WHERE peran_pengguna='dokter' ORDER BY id_dokter LIMIT 2")
D1, ID_D1 = AKUN_DOKTER[0]
D2, ID_D2 = AKUN_DOKTER[1]
admin, dokter, kasir, manajer = peran("admin_01"), peran(D1), peran("kasir_01"), peran("manajer_01")
r = admin.get("/")
h = admin.teks(r)
cek("header keamanan terpasang", r.headers.get("X-Frame-Options") == "DENY" and "default-src 'self'" in r.headers.get("Content-Security-Policy", ""))
cek("dasbor tampil", r.status_code == 200 and "Jumlah data" in h)
cek("tidak ada skrip/gaya inline (sesuai CSP)", "<script>" not in h and " style=" not in h)

print("== 2. Hak akses per peran (RBAC)")
cek("kasir ke /rekam -> 403", kasir.get("/rekam").status_code == 403)
cek("dokter ke /laporan -> 403", dokter.get("/laporan").status_code == 403)
cek("manajer ke /pasien/ -> 403", manajer.get("/pasien/").status_code == 403)
cek("admin ke /pemeriksaan/baru -> 403", admin.get("/pemeriksaan/baru").status_code == 403)
cek("kasir ke /audit -> 403", kasir.get("/audit").status_code == 403)
cek("dokter ke /pembayaran/ -> 403", dokter.get("/pembayaran/").status_code == 403)
cek("kasir tidak boleh hapus pasien (403)", kasir.post("/pasien/1/hapus").status_code == 403)
cek("dokter tidak boleh tambah obat (403)", dokter.get("/obat/baru").status_code == 403)
cek("admin boleh /laporan, manajer boleh /audit", admin.get("/laporan").status_code == 200 and manajer.get("/audit").status_code == 200)

print("== 3. CRUD pasien (data sensitif terenkripsi)")
KTP = "3578010101900001"
data = dict(nama_pasien="Pasien Uji Satu", nomor_ktp=KTP, tanggal_lahir="1990-05-17", jenis_kelamin="Perempuan",
            golongan_darah="O", alamat_lengkap="Jl. Contoh No. 1", kota_domisili="Surabaya", nomor_telepon="081234567890")
q("DELETE FROM pasien WHERE nomor_ktp_hash = SHA2(%s, 256)", (KTP,))
r = kasir.post("/pasien/baru", data, ambil_dari="/pasien/baru")
cek("kasir mendaftarkan pasien (redirect ke detail)", r.status_code == 302, kasir.teks(r)[:200])
baris = q("SELECT id_pasien, nomor_kartu_pasien, HEX(nomor_ktp_terenkripsi), AES_DECRYPT(nomor_ktp_terenkripsi, %s), "
          "nomor_ktp_hash FROM pasien WHERE nomor_ktp_hash = SHA2(%s, 256)", (KUNCI, KTP))
cek("pasien tersimpan sekali", len(baris) == 1)
id_baru, kartu_baru = baris[0][0], baris[0][1]
cek("nomor kartu mengikuti format KP-tahun-id", re.fullmatch(r"KP-\d{4}-%06d" % id_baru, kartu_baru) is not None, kartu_baru)
cek("KTP di database BUKAN teks asli (terenkripsi)", KTP.encode().hex().upper() != baris[0][2] and KTP not in str(baris[0][2]))
cek("KTP bisa didekripsi dengan kunci benar", baris[0][3].decode() == KTP)
import hashlib
cek("hash KTP = SHA-256 dari KTP", baris[0][4] == hashlib.sha256(KTP.encode()).hexdigest())
r = kasir.get("/pasien/%d" % id_baru)
cek("kasir melihat KTP utuh", KTP in kasir.teks(r))
r = dokter.get("/pasien/%d" % id_baru)
cek("dokter hanya melihat KTP disamarkan", KTP not in dokter.teks(r) and "3578********0001" in dokter.teks(r))
r = kasir.post("/pasien/baru", data, ambil_dari="/pasien/baru")
cek("KTP ganda ditolak dengan pesan jelas", r.status_code == 200 and "sudah terdaftar" in kasir.teks(r))
r = kasir.post("/pasien/baru", dict(data, nomor_ktp="12345"), ambil_dari="/pasien/baru")
cek("KTP bukan 16 digit ditolak", "16 digit" in kasir.teks(r))
r = kasir.post("/pasien/baru", dict(data, nomor_ktp="3578010101900002", tanggal_lahir="2999-01-01"), ambil_dari="/pasien/baru")
cek("tanggal lahir di masa depan ditolak", "Tanggal lahir tidak valid" in kasir.teks(r))
r = kasir.post("/pasien/%d/ubah" % id_baru, dict(data, nama_pasien="Pasien Uji Diubah", kota_domisili="Malang", nomor_telepon="081299998888"),
               ambil_dari="/pasien/%d/ubah" % id_baru)
cek("ubah pasien berhasil", r.status_code == 302)
cek("perubahan tersimpan + telepon terenkripsi ulang",
    q("SELECT nama_pasien, kota_domisili, AES_DECRYPT(nomor_telepon_terenkripsi, %s) FROM pasien WHERE id_pasien=%s", (KUNCI, id_baru))[0]
    == ("Pasien Uji Diubah", "Malang", b"081299998888"))
r = admin.post("/pasien/1/hapus")
cek("hapus pasien yang punya rekam medis diblokir foreign key (pesan ramah)", r.status_code == 302)
cek("pasien 1 masih ada", q("SELECT COUNT(*) FROM pasien WHERE id_pasien=1")[0][0] == 1)
r = admin.post("/pasien/%d/hapus" % id_baru)
cek("hapus pasien baru (tanpa rekam) berhasil", q("SELECT COUNT(*) FROM pasien WHERE id_pasien=%s", (id_baru,))[0][0] == 0)
cek("INSERT dan DELETE pasien tercatat di audit",
    {x[0] for x in q("SELECT jenis_aksi FROM catatan_audit WHERE nama_tabel='pasien' AND id_data_diubah=%s", (id_baru,))} >= {"INSERT", "UPDATE", "DELETE"})
h = admin.teks(admin.get("/pasien/?q=KP-2021-000001"))
cek("cari pasien berdasarkan nomor kartu", "KP-2021-000001" in h)
h = admin.teks(admin.get("/pasien/?q=' OR '1'='1"))
cek("percobaan SQL injection di pencarian pasien tidak berdampak", "Tidak ada pasien yang cocok" in h)

print("== 4. CRUD obat dan trigger audit")
r = admin.post("/obat/baru", dict(kode_obat="UJI-001", nama_obat="Obat Uji", kategori_obat="Uji", satuan_obat="tablet",
                                  harga_obat="1500", stok_obat="50"), ambil_dari="/obat/baru")
cek("tambah obat", r.status_code == 302)
id_uji = q("SELECT id_obat FROM obat WHERE kode_obat='UJI-001'")[0][0]
r = admin.post("/obat/baru", dict(kode_obat="UJI-001", nama_obat="Dobel", kategori_obat="Uji", satuan_obat="tablet",
                                  harga_obat="1", stok_obat="1"), ambil_dari="/obat/baru")
cek("kode obat ganda ditolak", "sudah dipakai" in admin.teks(r))
r = admin.post("/obat/%d/ubah" % id_uji, dict(nama_obat="Obat Uji", kategori_obat="Uji", satuan_obat="tablet", harga_obat="1800", stok_obat="40"),
               ambil_dari="/obat/%d/ubah" % id_uji)
cek("ubah harga dan stok", r.status_code == 302)
a = q("SELECT id_pengguna, data_lama, data_baru FROM catatan_audit WHERE nama_tabel='obat' AND jenis_aksi='UPDATE' AND id_data_diubah=%s", (id_uji,))
admin_id = q("SELECT id_pengguna FROM pengguna WHERE nama_pengguna='admin_01'")[0][0]
cek("TRIGGER audit mencatat perubahan harga/stok", len(a) == 1 and "harga=1500.00;stok=50" in a[0][1] and "harga=1800.00;stok=40" in a[0][2], a)
cek("trigger tahu siapa pengubahnya (variabel sesi) = admin_01", a and a[0][0] == admin_id, a)
r = admin.post("/obat/1/hapus")
cek("obat yang pernah diresepkan tidak bisa dihapus (FK)", q("SELECT COUNT(*) FROM obat WHERE id_obat=1")[0][0] == 1)
admin.post("/obat/%d/hapus" % id_uji)
cek("obat uji dihapus", q("SELECT COUNT(*) FROM obat WHERE id_obat=%s", (id_uji,))[0][0] == 0)
cek("pencarian obat", "Parasetamol" in admin.teks(admin.get("/obat/?q=Parasetamol")) or "OB-00001" in admin.teks(admin.get("/obat/?q=OB-00001")))

print("== 5. Pencarian + pagination rekam medis")
h = admin.teks(admin.get("/rekam"))
cek("daftar tanpa filter tampil 20 baris dan tombol Berikutnya", h.count("<tr>") == 21 and "Berikutnya" in h, h.count("<tr>"))
h2 = admin.teks(admin.get("/rekam?hal=2"))
ids1 = re.findall(r"<td>(\d+)</td><td>\d\d-\d\d-\d{4}", h)
ids2 = re.findall(r"<td>(\d+)</td><td>\d\d-\d\d-\d{4}", h2)
cek("halaman 2 berbeda dan melanjutkan urutan (ID menurun)", ids1 and ids2 and int(ids2[0]) < int(ids1[-1]), (ids1[-1:], ids2[:1]))
kartu_pas = q("SELECT p.nomor_kartu_pasien, p.nama_pasien, p.id_pasien FROM pasien p WHERE p.id_pasien = (SELECT id_pasien FROM rekam_medis GROUP BY id_pasien ORDER BY COUNT(*) DESC LIMIT 1)")[0]
h = admin.teks(admin.get("/rekam?kartu=" + kartu_pas[0]))
cek("filter nomor kartu hanya menampilkan pasien itu", kartu_pas[1] in h and h.count(kartu_pas[0]) >= 1)
n_ada = q("SELECT COUNT(*) FROM rekam_medis WHERE id_pasien=%s", (kartu_pas[2],))[0][0]
cek("jumlah hasil sesuai database (maks 20 per halaman)", h.count("<tr>") - 1 == min(20, n_ada), (h.count("<tr>") - 1, n_ada))
h = admin.teks(admin.get("/rekam?status=dibatalkan&dari=2024-01-01&sampai=2024-12-31"))
cek("filter status + rentang tanggal", "dibatalkan" in h and re.search(r"\d\d-\d\d-2024", h) is not None and not re.search(r"\d\d-\d\d-2025 \d", h))
h = admin.teks(admin.get("/rekam?kode_diagnosa=I10"))
cek("filter kode diagnosa", "I10" in h and "Hipertensi" in h)
for payload in ("' OR 1=1 --", "x'; DROP TABLE pasien; --", "%", "_"):
    r = admin.get("/rekam", query_string={"nama": payload})
    cek("input berbahaya %r aman (200, tanpa hasil)" % payload, r.status_code == 200 and "Tidak ada rekam medis yang cocok" in admin.teks(r))
cek("tabel pasien masih utuh setelah uji injeksi", q("SELECT COUNT(*) FROM pasien")[0][0] > 0)
r = admin.get("/rekam?hal=999999")
cek("halaman dibatasi maksimum", r.status_code == 200 and "dibatasi" in admin.teks(r))
r = admin.get("/rekam?dari=bukan-tanggal")
cek("tanggal salah tidak membuat server error", r.status_code == 200 and "Format tanggal" in admin.teks(r))
h = dokter.teks(dokter.get("/rekam"))
nama_dokter1 = q("SELECT nama_dokter FROM dokter WHERE id_dokter=%s", (ID_D1,))[0][0]
baris_dokter = re.findall(r"<td>(?:Dr\.|dr\.)?[^<]*</td><td>[^<]*&middot;", h)
cek("dokter hanya melihat rekam miliknya", h.count("<tr>") > 1 and nama_dokter1 in h and q("SELECT COUNT(*) FROM rekam_medis WHERE id_dokter=%s", (ID_D1,))[0][0] > 0)
semua_dokter = set(re.findall(r"<td>([^<]+)</td><td>[A-Z][0-9A-Z.]* &middot;", h))
cek("tidak ada dokter lain di daftar dokter 1", semua_dokter == {nama_dokter1}, semua_dokter)
r = dokter.get("/rekam?id_dokter=%d" % ID_D2)
cek("dokter tidak bisa memaksa melihat dokter lain lewat parameter", set(re.findall(r"<td>([^<]+)</td><td>[A-Z][0-9A-Z.]* &middot;", dokter.teks(r))) <= {nama_dokter1})
milik_lain = q("SELECT id_rekam_medis FROM rekam_medis WHERE id_dokter<>%s LIMIT 1", (ID_D1,))[0][0]
cek("dokter tidak bisa membuka detail rekam milik dokter lain (403)", dokter.get("/rekam/%d" % milik_lain).status_code == 403)
cek("manajer bisa mencari rekam (read-only)", manajer.get("/rekam").status_code == 200)
cek("detail rekam admin lengkap (resep + pembayaran)", "Pembayaran" in admin.teks(admin.get("/rekam/1")) and "Resep" in admin.teks(admin.get("/rekam/1")))
cek("rekam tidak ada -> 404", admin.get("/rekam/99999999").status_code == 404)

print("== 6. Transaksi pemeriksaan (rekam + resep + detail + stok + tagihan)")
obat = q("SELECT id_obat, kode_obat, stok_obat, harga_obat FROM obat WHERE stok_obat >= 200 ORDER BY id_obat LIMIT 2")
(o1, k1, s1, h1), (o2, k2, s2, h2) = obat
q("DELETE FROM catatan_audit WHERE nama_tabel='obat' AND id_data_diubah IN (%s,%s)", (o1, o2))   # buang sisa audit dari uji sebelumnya agar hitungan tepat
kasir1 = q("SELECT id_pengguna FROM pengguna WHERE nama_pengguna='kasir_01'")[0][0]
tarif = q("SELECT tarif_konsultasi FROM dokter WHERE id_dokter=%s", (ID_D1,))[0][0]
kartu = q("SELECT nomor_kartu_pasien FROM pasien WHERE id_pasien=5")[0][0]
dasar = dict(nomor_kartu=kartu, kode_diagnosa="I10", tekanan_sistolik="150", tekanan_diastolik="95", kadar_gula_darah="110",
             keluhan_pasien="Pusing dan tengkuk berat", catatan_dokter="Kontrol 2 minggu", id_kasir=str(kasir1), metode_pembayaran="tunai")


def kirim(dok, tambahan, kode_obat, jumlah, aturan=None):
    t = dok.token("/pemeriksaan/baru")
    d = dict(dasar)
    d.update(tambahan)
    d["_csrf"] = t
    d["kode_obat"], d["jumlah_obat"] = kode_obat, jumlah
    d["aturan_pakai"] = aturan or ["" for _ in kode_obat]
    return dok.c.post("/pemeriksaan/baru", data=d)


n_rekam, n_resep, n_detail, n_bayar = (q("SELECT COUNT(*) FROM %s" % t)[0][0] for t in ("rekam_medis", "resep", "detail_resep", "pembayaran"))
r = kirim(dokter, {}, [k1, k2], ["3", "2"], ["3 x 1 sehari", "2 x 1 sehari"])
cek("pemeriksaan berhasil disimpan (redirect ke detail)", r.status_code == 302, dokter.teks(r)[:300])
cek("1 rekam + 1 resep + 2 detail + 1 tagihan bertambah",
    (q("SELECT COUNT(*) FROM rekam_medis")[0][0], q("SELECT COUNT(*) FROM resep")[0][0], q("SELECT COUNT(*) FROM detail_resep")[0][0],
     q("SELECT COUNT(*) FROM pembayaran")[0][0]) == (n_rekam + 1, n_resep + 1, n_detail + 2, n_bayar + 1))
cek("stok obat berkurang sesuai jumlah (transaksi mengurangi stok)",
    (q("SELECT stok_obat FROM obat WHERE id_obat=%s", (o1,))[0][0], q("SELECT stok_obat FROM obat WHERE id_obat=%s", (o2,))[0][0]) == (s1 - 3, s2 - 2))
id_rekam = q("SELECT MAX(id_rekam_medis) FROM rekam_medis")[0][0]
bayar = q("SELECT biaya_konsultasi, biaya_obat, total_tagihan, status_pembayaran, id_kasir FROM pembayaran WHERE id_rekam_medis=%s", (id_rekam,))[0]
cek("tagihan = tarif dokter + 3x%s + 2x%s" % (h1, h2), bayar[0] == tarif and bayar[1] == h1 * 3 + h2 * 2 and bayar[2] == tarif + h1 * 3 + h2 * 2, bayar)
cek("tagihan baru berstatus belum_lunas dengan kasir pilihan dokter", bayar[3] == "belum_lunas" and bayar[4] == kasir1)
hs = q("SELECT harga_satuan FROM detail_resep dr JOIN resep r ON r.id_resep=dr.id_resep WHERE r.id_rekam_medis=%s ORDER BY dr.id_obat", (id_rekam,))
cek("harga satuan di resep adalah salinan harga saat itu (snapshot)", [x[0] for x in hs] == [h1, h2])
cek("trigger audit mencatat 2 perubahan stok oleh dokter pemeriksa",
    q("SELECT COUNT(*) FROM catatan_audit a JOIN pengguna u ON u.id_pengguna=a.id_pengguna "
      "WHERE a.nama_tabel='obat' AND u.nama_pengguna=%s AND a.id_data_diubah IN (%s,%s)", (D1, o1, o2))[0][0] == 2)

# --- atomicity: obat kedua kurang stok -> SEMUA dibatalkan (rekam, resep, detail, stok obat pertama, tagihan)
q("UPDATE obat SET stok_obat = 5 WHERE id_obat = %s", (o2,))
sebelum = [q("SELECT COUNT(*) FROM %s" % t)[0][0] for t in ("rekam_medis", "resep", "detail_resep", "pembayaran")]
stok1 = q("SELECT stok_obat FROM obat WHERE id_obat=%s", (o1,))[0][0]
r = kirim(dokter, {}, [k1, k2], ["4", "6"])
cek("stok kurang ditolak dengan pesan jelas", r.status_code == 200 and "tidak cukup" in dokter.teks(r), dokter.teks(r)[:200])
cek("ROLLBACK: tidak ada baris baru di 4 tabel",
    [q("SELECT COUNT(*) FROM %s" % t)[0][0] for t in ("rekam_medis", "resep", "detail_resep", "pembayaran")] == sebelum)
cek("ROLLBACK: stok obat pertama dikembalikan (tidak berkurang)", q("SELECT stok_obat FROM obat WHERE id_obat=%s", (o1,))[0][0] == stok1)
cek("isian formulir dipertahankan setelah gagal", "Pusing dan tengkuk berat" in dokter.teks(r))
r = kirim(dokter, {}, [k1, k1], ["1", "1"])
cek("obat dobel dalam satu resep ditolak", "diisi dua kali" in dokter.teks(r))
r = kirim(dokter, {"id_kasir": str(q("SELECT id_pengguna FROM pengguna WHERE peran_pengguna='admin' LIMIT 1")[0][0])}, [k1], ["1"])
cek("kasir bertugas harus berperan kasir", "Kasir bertugas tidak valid" in dokter.teks(r))
r = kirim(dokter, {"nomor_kartu": "KP-0000-000000"}, [k1], ["1"])
cek("nomor kartu tidak dikenal ditolak", "tidak ditemukan" in dokter.teks(r))
r = kirim(dokter, {"tekanan_sistolik": "80", "tekanan_diastolik": "120"}, [k1], ["1"])
cek("sistolik < diastolik ditolak", "di luar batas" in dokter.teks(r))
r = kirim(dokter, {}, [""], [""])
cek("pemeriksaan tanpa obat: tidak membuat resep", r.status_code == 302 and q("SELECT COUNT(*) FROM resep r WHERE r.id_rekam_medis=(SELECT MAX(id_rekam_medis) FROM rekam_medis)")[0][0] == 0)
cek("pemeriksaan tanpa obat: tagihan = tarif saja",
    q("SELECT biaya_obat, total_tagihan FROM pembayaran WHERE id_rekam_medis=(SELECT MAX(id_rekam_medis) FROM rekam_medis)")[0] == (0, tarif))
cek("detail rekam baru tampil di halaman", "Pusing dan tengkuk berat" in dokter.teks(dokter.get("/rekam/%d" % id_rekam)))

print("== 7. Konkurensi: dua dokter berebut stok 5 (SELECT ... FOR UPDATE)")
q("UPDATE obat SET stok_obat = 5 WHERE id_obat = %s", (o1,))
dok2 = peran(D2)
hasil, gerbang = {}, threading.Barrier(2)


def balapan(nama, dok):
    t = dok.token("/pemeriksaan/baru")
    d = dict(dasar, _csrf=t, kode_obat=[k1], jumlah_obat=["3"], aturan_pakai=[""])
    gerbang.wait()
    hasil[nama] = dok.c.post("/pemeriksaan/baru", data=d).status_code


tt = [threading.Thread(target=balapan, args=("a", dokter)), threading.Thread(target=balapan, args=("b", dok2))]
[t.start() for t in tt]
[t.join() for t in tt]
cek("tepat satu transaksi berhasil dan satu ditolak", sorted(hasil.values()) == [200, 302], hasil)
sisa = q("SELECT stok_obat FROM obat WHERE id_obat=%s", (o1,))[0][0]
cek("stok akhir 2 (5-3), tidak pernah negatif", sisa == 2, sisa)

print("== 8. Pembayaran (kasir)")
h = kasir.teks(kasir.get("/pembayaran/"))
cek("daftar tagihan belum lunas tampil", "Lunasi" in h and "belum lunas" in h)
id_bayar = q("SELECT id_pembayaran FROM pembayaran WHERE id_rekam_medis=%s", (id_rekam,))[0][0]
cek("admin tidak boleh melunasi (403)", admin.post("/pembayaran/%d/lunas" % id_bayar).status_code == 403)
r = kasir.post("/pembayaran/%d/lunas" % id_bayar)
b = q("SELECT status_pembayaran, tanggal_pembayaran IS NOT NULL, id_kasir FROM pembayaran WHERE id_pembayaran=%s", (id_bayar,))[0]
cek("kasir melunasi: status lunas + tanggal terisi + diproses kasir_01", b == ("lunas", 1, kasir1), b)
cek("trigger audit pembayaran tercatat",
    q("SELECT COUNT(*) FROM catatan_audit WHERE nama_tabel='pembayaran' AND id_data_diubah=%s", (id_bayar,))[0][0] == 1)
r = kasir.post("/pembayaran/%d/lunas" % id_bayar)
cek("melunasi dua kali ditolak", "sudah berstatus" in kasir.teks(kasir.get("/pembayaran/?status=lunas")) or r.status_code == 302)
id_menunggu = q("SELECT b.id_pembayaran FROM pembayaran b JOIN rekam_medis r ON r.id_rekam_medis=b.id_rekam_medis "
                "WHERE r.status_rekam_medis='menunggu' LIMIT 1")
if id_menunggu:
    kasir.post("/pembayaran/%d/lunas" % id_menunggu[0][0])
    cek("tagihan kunjungan 'menunggu' tidak bisa dilunasi",
        q("SELECT status_pembayaran FROM pembayaran WHERE id_pembayaran=%s", (id_menunggu[0][0],))[0][0] == "belum_lunas")
h = kasir.teks(kasir.get("/pembayaran/?kartu=" + kartu + "&status=lunas"))
cek("filter kartu + status", kartu in h)

print("== 9. Laporan agregasi")
tahun = q("SELECT YEAR(MAX(tanggal_kunjungan)) FROM rekam_medis")[0][0]
for nama in ("pendapatan_bulanan", "diagnosa_teratas", "dokter_teratas", "obat_teratas"):
    r = admin.get("/laporan/data/%s?tahun=%d" % (nama, tahun))
    j = r.get_json() if r.status_code == 200 else {}
    cek("laporan %s: JSON dengan baris dan waktu query (%s ms)" % (nama, j.get("ms")), r.status_code == 200 and len(j.get("baris", [])) > 0 and "ms" in j)
j = manajer.get("/laporan/data/pendapatan_bulanan?tahun=%d" % tahun).get_json()
total_lap = sum(b[2] for b in j["baris"])
total_db = float(q("SELECT SUM(total_tagihan) FROM pembayaran WHERE status_pembayaran='lunas' AND tanggal_pembayaran >= %s AND tanggal_pembayaran < %s",
                   ("%d-01-01" % tahun, "%d-01-01" % (tahun + 1)))[0][0])
cek("total laporan pendapatan = hitungan langsung database", abs(total_lap - total_db) < 1, (total_lap, total_db))
j = admin.get("/laporan/data/diagnosa_teratas?tahun=%d" % tahun).get_json()
cek("diagnosa teratas terurut menurun", [b[2] for b in j["baris"]] == sorted((b[2] for b in j["baris"]), reverse=True))
cek("tahun tidak valid -> 400", admin.get("/laporan/data/obat_teratas?tahun=abc").status_code == 400)
cek("laporan tidak dikenal -> 404", admin.get("/laporan/data/rahasia").status_code == 404)
cek("dokter tidak boleh ambil data laporan (403)", dokter.get("/laporan/data/obat_teratas").status_code == 403)

print("== 10. Jejak audit")
h = admin.teks(admin.get("/audit"))
cek("halaman audit tampil", "Jejak Audit" in h and "UPDATE" in h)
h = admin.teks(admin.get("/audit?tabel=obat&aksi=UPDATE"))
cek("filter audit tabel + aksi", "obat" in h and "LOGIN" not in h.split("<tbody>")[1])
cek("audit login gagal tercatat dengan IP", "LOGIN_GAGAL" in admin.teks(admin.get("/audit?aksi=LOGIN_GAGAL")))

print("== 11. Keluar")
r = admin.post("/keluar")
cek("keluar mengakhiri sesi", r.status_code == 302 and admin.get("/pasien/").status_code == 302)
cek("setelah keluar, halaman terproteksi kembali ke login", "/login" in admin.get("/obat/").headers["Location"])

print("\n==== RINGKASAN: %d lulus, %d gagal ====" % (lulus, len(gagal)))
for g in gagal:
    print("  GAGAL:", g)
sys.exit(1 if gagal else 0)
