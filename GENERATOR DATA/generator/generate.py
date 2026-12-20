#!/usr/bin/env python3
"""
generate.py : pembuat data fiktif klinik_kesehatan (Tahap 2)
Hanya memakai pustaka bawaan Python (tidak perlu pip install).
Keluaran: file CSV per tabel di folder out/.
Pemakaian : python generate.py                (5.000.000 rekam medis)
            python generate.py --rekam 100000 (uji skala kecil)
Seed tetap (2026) sehingga hasil selalu sama.
"""
import argparse
import csv
import os
import random
import sys
import time
from bisect import bisect_right
from datetime import date, timedelta

ap = argparse.ArgumentParser()
ap.add_argument("--rekam", type=int, default=5_000_000)
ap.add_argument("--seed", type=int, default=2026)
ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
args = ap.parse_args()

R = random.Random(args.seed)
rnd = R.random
gauss = R.gauss
os.makedirs(args.out, exist_ok=True)
T0 = time.time()

AWAL = date(2021, 1, 1)
AKHIR = date(2026, 12, 14)
N_HARI = (AKHIR - AWAL).days + 1
TGL = [(AWAL + timedelta(days=i)).isoformat() for i in range(N_HARI)]
HMS = [f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}" for s in range(86400)]
HARI_MINGGU = [(AWAL + timedelta(days=i)).weekday() for i in range(N_HARI)]
HARI_BATAS_DOKTER_AKTIF = (date(2026, 6, 14) - AWAL).days

N_REKAM = args.rekam
N_PASIEN = max(2000, N_REKAM // 25)
N_DOKTER = 3000
N_DIAGNOSA = 3000
N_OBAT = 3000


def tulis(nama):
    f = open(os.path.join(args.out, nama + ".csv"), "w", newline="", encoding="utf-8")
    return f, csv.writer(f, lineterminator="\n")


def pilih_kumulatif(bobot):
    c, t = [], 0.0
    for b in bobot:
        t += b
        c.append(t)
    return c


def ambil(cum):
    i = bisect_right(cum, rnd() * cum[-1])
    return i if i < len(cum) else len(cum) - 1


def acak_berbobot(daftar, bobot):
    return daftar[ambil(pilih_kumulatif(bobot))]


# ---------------------------------------------------------------- spesialisasi
SPESIALISASI = [
    ("Umum", 30), ("Penyakit Dalam", 9), ("Anak", 8), ("Kandungan dan Kebidanan", 7), ("Bedah Umum", 5),
    ("Saraf", 4), ("THT", 4), ("Mata", 4), ("Kulit dan Kelamin", 4), ("Jantung dan Pembuluh Darah", 4),
    ("Paru", 3), ("Gigi dan Mulut", 3), ("Ortopedi", 3), ("Urologi", 2), ("Gizi Klinik", 2),
    ("Kejiwaan", 2), ("Rehabilitasi Medik", 2), ("Radiologi", 1.5), ("Patologi Klinik", 1.5),
    ("Anestesi", 1.5), ("Bedah Saraf", 1), ("Bedah Anak", 1), ("Bedah Plastik", 1), ("Endokrin", 1.5),
    ("Ginjal dan Hipertensi", 1.5), ("Gastroenterologi", 1.5), ("Hematologi Onkologi", 1),
    ("Geriatri", 1), ("Kedokteran Olahraga", 0.8), ("Kedokteran Okupasi", 0.8),
]
f, w = tulis("spesialisasi")
for i, (n, _) in enumerate(SPESIALISASI, 1):
    w.writerow([i, n])
f.close()
SP_BOBOT = [b for _, b in SPESIALISASI]
SP_TARIF_DASAR = {1: 90000, 12: 120000}

# ---------------------------------------------------------------------- dokter
NAMA_L = ["Budi", "Agus", "Slamet", "Hendra", "Rizky", "Dimas", "Fajar", "Andi", "Bagas", "Yusuf", "Eko", "Wahyu",
          "Reza", "Arief", "Joko", "Taufik", "Hadi", "Irfan", "Bayu", "Dedi", "Gilang", "Hasan", "Ilham", "Krisna",
          "Lutfi", "Mahendra", "Nanda", "Oki", "Putra", "Rama", "Satria", "Tri", "Umar", "Vino", "Yoga", "Zainal",
          "Adit", "Bima", "Candra", "Doni", "Erwin", "Farid", "Galih", "Haris", "Imam", "Januar", "Kevin", "Lukman"]
NAMA_P = ["Siti", "Dewi", "Rina", "Sri", "Ayu", "Putri", "Nur", "Fitri", "Indah", "Lestari", "Wulan", "Maya",
          "Citra", "Dian", "Eka", "Fira", "Gita", "Hana", "Intan", "Jihan", "Kartika", "Laras", "Mega", "Novi",
          "Olivia", "Permata", "Qonita", "Ratna", "Sari", "Tika", "Umi", "Vina", "Winda", "Yuni", "Zahra", "Anisa",
          "Bella", "Cahya", "Diah", "Elsa", "Farah", "Gina", "Hesti", "Ira", "Julia", "Kirana", "Lia", "Mira"]
NAMA_BELAKANG = ["Santoso", "Wijaya", "Pratama", "Saputra", "Hidayat", "Rahman", "Kusuma", "Nugroho", "Setiawan",
                 "Susanto", "Purnama", "Hakim", "Wibowo", "Utomo", "Firmansyah", "Ramadhan", "Lestari", "Handayani",
                 "Anggraini", "Permana", "Maulana", "Fauzi", "Gunawan", "Halim", "Iskandar", "Kurniawan", "Mulyadi",
                 "Nasution", "Oktaviani", "Prasetyo", "Qodir", "Rahayu", "Suryani", "Tanjung", "Utami", "Vidiyanti",
                 "Wahyudi", "Yulianto", "Zulkarnain", "Siregar", "Harahap", "Lubis", "Simanjuntak", "Hutapea",
                 "Pangestu", "Budiman", "Cahyono", "Darmawan", "Effendi", "Ginting", "Hartono", "Irawan"]


def nama_orang(pria):
    return (R.choice(NAMA_L) if pria else R.choice(NAMA_P)) + " " + R.choice(NAMA_BELAKANG)


SP_SINGKAT = {i: "Sp." + "".join(x[0] for x in n.replace(" dan ", " ").split()).upper()
              for i, (n, _) in enumerate(SPESIALISASI, 1)}
sp_list = list(range(1, len(SPESIALISASI) + 1)) + R.choices(range(1, len(SPESIALISASI) + 1), weights=SP_BOBOT,
                                                            k=N_DOKTER - len(SPESIALISASI))
R.shuffle(sp_list)
dokter_aktif = [rnd() < 0.95 for _ in range(N_DOKTER)]
dokter_tarif = [0] * N_DOKTER
f, w = tulis("dokter")
for i in range(N_DOKTER):
    sp = sp_list[i]
    dasar = SP_TARIF_DASAR.get(sp, R.choice([200000, 250000, 300000, 350000, 400000]))
    tarif = max(50000, int(round(dasar * (0.8 + rnd() * 0.4) / 5000.0)) * 5000)
    dokter_tarif[i] = tarif
    nama = "dr. " + nama_orang(rnd() < 0.5) + ("" if sp == 1 else ", " + SP_SINGKAT[sp])
    w.writerow([i + 1, sp, nama, "STR-%010d" % ((i * 7919 + 13579) % 10 ** 10), tarif,
                "aktif" if dokter_aktif[i] else "nonaktif"])
f.close()
# popularitas dokter (tidak seragam): sedikit dokter sangat ramai
urut = list(range(N_DOKTER))
R.shuffle(urut)
pop = [0.0] * N_DOKTER
for rank, idx in enumerate(urut, 1):
    pop[idx] = 1.0 / (rank ** 0.45)
cum_dok_semua = pilih_kumulatif(pop)
aktif_idx = [i for i in range(N_DOKTER) if dokter_aktif[i]]
cum_dok_aktif = pilih_kumulatif([pop[i] for i in aktif_idx])

# -------------------------------------------------------------------- diagnosa
REAL = [
    ("I10", "Hipertensi esensial", "H"), ("E11.9", "Diabetes melitus tipe 2 tanpa komplikasi", "D"),
    ("J06.9", "Infeksi saluran pernapasan atas akut", "U"), ("K29.7", "Gastritis", "U"),
    ("A09", "Diare dan gastroenteritis", "U"), ("R51", "Sakit kepala", "U"), ("M54.5", "Nyeri punggung bawah", "U"),
    ("J20.9", "Bronkitis akut", "U"), ("L30.9", "Dermatitis", "U"), ("B34.9", "Infeksi virus", "U"),
    ("J45.9", "Asma", "U"), ("E78.5", "Hiperlipidemia", "U"), ("N39.0", "Infeksi saluran kemih", "U"),
    ("H10.9", "Konjungtivitis", "U"), ("K02.9", "Karies gigi", "U"), ("R50.9", "Demam", "U"),
    ("A90", "Demam berdarah dengue", "U"), ("E66.9", "Obesitas", "U"), ("D64.9", "Anemia", "U"),
    ("M79.1", "Nyeri otot", "U"), ("I20.9", "Angina pektoris", "H"), ("J18.9", "Pneumonia", "U"),
    ("K30", "Dispepsia", "U"), ("R42", "Pusing", "U"), ("H66.9", "Radang telinga tengah", "U"),
    ("L20.9", "Dermatitis atopik", "U"), ("G43.9", "Migrain", "U"), ("F41.9", "Gangguan kecemasan", "U"),
    ("M19.9", "Osteoartritis", "U"), ("E03.9", "Hipotiroidisme", "U"), ("Z00.0", "Pemeriksaan kesehatan umum", "U"),
    ("I11.9", "Penyakit jantung hipertensif", "H"), ("E11.65", "Diabetes melitus tipe 2 dengan hiperglikemia", "D"),
]
KELOMPOK = {"A": "Penyakit infeksi dan parasit", "B": "Penyakit infeksi virus", "C": "Neoplasma",
            "D": "Penyakit darah", "E": "Penyakit endokrin dan metabolik", "F": "Gangguan jiwa dan perilaku",
            "G": "Penyakit sistem saraf", "H": "Penyakit mata dan telinga", "I": "Penyakit sistem sirkulasi",
            "J": "Penyakit sistem pernapasan", "K": "Penyakit sistem pencernaan", "L": "Penyakit kulit",
            "M": "Penyakit otot dan tulang", "N": "Penyakit sistem kemih dan genital", "O": "Kehamilan dan persalinan",
            "Q": "Kelainan bawaan", "R": "Gejala dan tanda klinis", "S": "Cedera", "T": "Keracunan dan cedera lain"}
kode_terpakai = {k for k, _, _ in REAL}
diag = [(k, n, g) for k, n, g in REAL]
nomor = 0
while len(diag) < N_DIAGNOSA:
    h = R.choice(list(KELOMPOK))
    kode = "%s%02d.%d" % (h, R.randint(0, 99), R.randint(0, 9))
    if kode in kode_terpakai:
        continue
    kode_terpakai.add(kode)
    nomor += 1
    diag.append((kode, "%s, kondisi %s" % (KELOMPOK[h], kode), "U"))
f, w = tulis("diagnosa")
for i, (k, n, g) in enumerate(diag, 1):
    w.writerow([i, k, n])
f.close()
DIAG_GRUP = [g for _, _, g in diag]
n_real = len(REAL)
cum_real = pilih_kumulatif([1.0 / (r ** 0.85) for r in range(1, n_real + 1)])

# ------------------------------------------------------------------------ obat
BASE_OBAT = [
    ("Paracetamol", "Analgesik dan antipiretik", "tablet", 600), ("Ibuprofen", "Analgesik dan antipiretik", "tablet", 900),
    ("Asam mefenamat", "Analgesik dan antipiretik", "kaplet", 1200), ("Amoxicillin", "Antibiotik", "kapsul", 1500),
    ("Cefadroxil", "Antibiotik", "kapsul", 3500), ("Ciprofloxacin", "Antibiotik", "tablet", 2800),
    ("Azithromycin", "Antibiotik", "tablet", 9000), ("Metformin", "Antidiabetes", "tablet", 800),
    ("Glimepiride", "Antidiabetes", "tablet", 2500), ("Gliclazide", "Antidiabetes", "tablet", 2200),
    ("Amlodipine", "Antihipertensi", "tablet", 1000), ("Captopril", "Antihipertensi", "tablet", 700),
    ("Candesartan", "Antihipertensi", "tablet", 4500), ("Bisoprolol", "Antihipertensi", "tablet", 3000),
    ("Simvastatin", "Penurun kolesterol", "tablet", 1800), ("Atorvastatin", "Penurun kolesterol", "tablet", 3200),
    ("Omeprazole", "Antasida dan lambung", "kapsul", 2000), ("Lansoprazole", "Antasida dan lambung", "kapsul", 3000),
    ("Antasida", "Antasida dan lambung", "tablet", 500), ("Ranitidine", "Antasida dan lambung", "tablet", 900),
    ("Cetirizine", "Antihistamin", "tablet", 1100), ("Loratadine", "Antihistamin", "tablet", 1500),
    ("Chlorpheniramine", "Antihistamin", "tablet", 300), ("Salbutamol", "Obat pernapasan", "tablet", 600),
    ("Ambroxol", "Obat batuk", "tablet", 900), ("Dextromethorphan", "Obat batuk", "tablet", 800),
    ("Guaifenesin", "Obat batuk", "tablet", 700), ("Vitamin C", "Vitamin dan suplemen", "tablet", 400),
    ("Vitamin B kompleks", "Vitamin dan suplemen", "tablet", 500), ("Asam folat", "Vitamin dan suplemen", "tablet", 600),
    ("Zinc", "Vitamin dan suplemen", "tablet", 1000), ("Kalsium laktat", "Vitamin dan suplemen", "tablet", 700),
    ("Oralit", "Cairan dan elektrolit", "sachet", 2000), ("Loperamide", "Antidiare", "kapsul", 1100),
    ("Domperidone", "Antimual", "tablet", 1300), ("Ondansetron", "Antimual", "tablet", 4000),
    ("Diazepam", "Penenang", "tablet", 1500), ("Alprazolam", "Penenang", "tablet", 2500),
    ("Methylprednisolone", "Kortikosteroid", "tablet", 2200), ("Dexamethasone", "Kortikosteroid", "tablet", 900),
    ("Hydrocortisone", "Kortikosteroid", "tube", 15000), ("Salep gentamicin", "Obat kulit", "tube", 12000),
    ("Salep ketoconazole", "Obat kulit", "tube", 18000), ("Miconazole", "Obat kulit", "tube", 16000),
    ("Acyclovir", "Antivirus", "tablet", 2000), ("Fluconazole", "Antijamur", "kapsul", 6000),
    ("Metronidazole", "Antibiotik", "tablet", 900), ("Furosemide", "Diuretik", "tablet", 600),
    ("Spironolactone", "Diuretik", "tablet", 2500), ("Allopurinol", "Penyakit asam urat", "tablet", 800),
    ("Colchicine", "Penyakit asam urat", "tablet", 3000), ("Natrium diklofenak", "Analgesik dan antipiretik", "tablet", 1000),
    ("Meloxicam", "Analgesik dan antipiretik", "tablet", 1800), ("Tetes mata kloramfenikol", "Obat mata", "botol", 14000),
    ("Tetes telinga ofloxacin", "Obat telinga", "botol", 28000), ("Insulin glargine", "Antidiabetes", "pen", 180000),
    ("Aspirin", "Antiplatelet", "tablet", 500), ("Clopidogrel", "Antiplatelet", "tablet", 6500),
    ("Levothyroxine", "Obat tiroid", "tablet", 2200), ("Betahistine", "Obat vertigo", "tablet", 2500),
]
FAKTOR_DOSIS = [("100 mg", 0.8), ("250 mg", 1.0), ("500 mg", 1.4), ("1000 mg", 2.0), ("5 mg", 0.9)]
PRODUSEN = ["Farmaindo", "Medika Nusa", "Sehat Jaya", "Pharmalab", "Nusantara Farma", "Bina Husada", "Karya Medika",
            "Indo Sehat", "Mitra Farma", "Prima Obat"]
kombinasi = [(b, d, p) for b in BASE_OBAT for d in FAKTOR_DOSIS for p in PRODUSEN]
R.shuffle(kombinasi)
kombinasi = kombinasi[:N_OBAT]
obat_harga = [0] * N_OBAT
obat_satuan = [""] * N_OBAT
f, w = tulis("obat")
for i, (b, d, p) in enumerate(kombinasi):
    harga = max(300, int(round(b[3] * d[1] * (0.8 + rnd() * 0.6) / 100.0)) * 100)
    obat_harga[i] = harga
    obat_satuan[i] = b[2]
    stok = 0 if rnd() < 0.03 else min(20000, int(R.lognormvariate(6.3, 0.9)))
    w.writerow([i + 1, "OB-%05d" % (i + 1), "%s %s (%s)" % (b[0], d[0], p), b[1], b[2], harga, stok])
f.close()
urut = list(range(N_OBAT))
R.shuffle(urut)
popo = [0.0] * N_OBAT
for rank, idx in enumerate(urut, 1):
    popo[idx] = 1.0 / (rank ** 0.75)
cum_obat = pilih_kumulatif(popo)

# ---------------------------------------------------------------------- pasien
KOTA = [("Surabaya", 34), ("Sidoarjo", 14), ("Gresik", 8), ("Malang", 7), ("Mojokerto", 5), ("Pasuruan", 4),
        ("Jombang", 3), ("Lamongan", 3), ("Kediri", 3), ("Bangkalan", 2), ("Probolinggo", 2), ("Batu", 2),
        ("Madiun", 2), ("Jember", 2), ("Banyuwangi", 1.5), ("Blitar", 1.5), ("Jakarta", 2), ("Bandung", 1),
        ("Semarang", 1), ("Yogyakarta", 1), ("Denpasar", 0.5), ("Makassar", 0.5)]
cum_kota = pilih_kumulatif([b for _, b in KOTA])
JALAN = ["Mawar", "Melati", "Kenanga", "Anggrek", "Dahlia", "Kamboja", "Cempaka", "Flamboyan", "Diponegoro",
         "Ahmad Yani", "Pemuda", "Gubeng", "Darmo", "Raya Rungkut", "Kertajaya", "Manyar", "Mulyosari",
         "Ketintang", "Wonokromo", "Jemursari", "Nginden", "Sukolilo", "Menur", "Dharmahusada", "Tidar",
         "Kapas Krampung", "Bratang", "Siwalankerto", "Gayungan", "Pandugo", "Kebonsari", "Medokan Ayu",
         "Pucang Anom", "Karang Menjangan", "Mayjen Sungkono", "Basuki Rahmat", "Embong Malang", "Tunjungan"]
GOL = ["O", "B", "A", "AB"]
cum_gol = pilih_kumulatif([36, 29, 27, 8])
WILAYAH_KTP = ["3578", "3515", "3525", "3573", "3576", "3514", "3517", "3524", "3571", "3509"]
cum_wil = pilih_kumulatif([35, 15, 8, 8, 5, 4, 3, 3, 3, 3])
PREFIX_HP = ["0811", "0812", "0813", "0821", "0822", "0852", "0853", "0857", "0858", "0877", "0878", "0895",
             "0896", "0881"]
UMUR = [(0, 12, 12), (13, 17, 7), (18, 30, 22), (31, 45, 25), (46, 60, 20), (61, 85, 14)]
cum_umur = pilih_kumulatif([u[2] for u in UMUR])

hari_daftar = []
base = int(0.20 * N_PASIEN)
for _ in range(base):
    hari_daftar.append(int(rnd() * 30))
rentang = N_HARI - 45
for _ in range(N_PASIEN - base):
    hari_daftar.append(int(rentang * (rnd() ** 0.7)))
hari_daftar.sort()
nreg = [0] * N_HARI
for h in hari_daftar:
    nreg[h] += 1
for d in range(1, N_HARI):
    nreg[d] += nreg[d - 1]

ktp_terpakai = set()
f, w = tulis("pasien")
for i in range(1, N_PASIEN + 1):
    pria = rnd() < 0.49
    hd = hari_daftar[i - 1]
    u = UMUR[ambil(cum_umur)]
    lahir = AWAL + timedelta(days=hd) - timedelta(days=int((u[0] + (u[1] - u[0] + 1) * rnd()) * 365.25))
    while True:
        tgl = lahir.day + (0 if pria else 40)
        ktp = "%s%02d%02d%02d%02d%04d" % (WILAYAH_KTP[ambil(cum_wil)], R.randint(1, 30), tgl, lahir.month,
                                          lahir.year % 100, R.randint(1, 9999))
        assert len(ktp) == 16
        if ktp not in ktp_terpakai:
            ktp_terpakai.add(ktp)
            break
    hp = R.choice(PREFIX_HP) + "".join(R.choice("0123456789") for _ in range(R.choice([7, 8])))
    alamat = "Jl. %s No. %d, RT %02d/RW %02d" % (R.choice(JALAN), R.randint(1, 180), R.randint(1, 15),
                                                 R.randint(1, 12))
    w.writerow([i, "KP-%d-%06d" % ((AWAL + timedelta(days=hd)).year, i), ktp, nama_orang(pria), lahir.isoformat(),
                "Laki-laki" if pria else "Perempuan", alamat, KOTA[ambil(cum_kota)][0], GOL[ambil(cum_gol)], hp,
                TGL[hd] + " " + HMS[R.randint(7 * 3600, 17 * 3600)]])
f.close()
del ktp_terpakai

# -------------------------------------------------------------------- pengguna
akun_dokter = R.sample(aktif_idx, 20)
f, w = tulis("pengguna")
HASH_SEMENTARA = "BELUM_DISET"
pid = 0
KASIR_IDS = []
for n in range(1, 4):
    pid += 1
    w.writerow([pid, "\\N", "admin_%02d" % n, HASH_SEMENTARA, "admin", "aktif", "2021-01-01 08:00:00"])
for n in range(1, 6):
    pid += 1
    w.writerow([pid, "\\N", "manajer_%02d" % n, HASH_SEMENTARA, "manajer", "aktif", "2021-01-01 08:00:00"])
for n in range(1, 21):
    pid += 1
    KASIR_IDS.append(pid)
    w.writerow([pid, "\\N", "kasir_%02d" % n, HASH_SEMENTARA, "kasir", "aktif", "2021-01-01 08:00:00"])
for di in akun_dokter:
    pid += 1
    w.writerow([pid, di + 1, "dokter_%04d" % (di + 1), HASH_SEMENTARA, "dokter", "aktif", "2021-01-01 08:00:00"])
f.close()

# ----------------------------------------------- rekam_medis, resep, detail, bayar
KELUHAN_H = ["Sakit kepala dan tengkuk terasa berat", "Pusing terutama pagi hari", "Jantung berdebar",
             "Kontrol tekanan darah rutin", "Leher kaku dan kepala berat", "Nyeri dada ringan"]
KELUHAN_D = ["Sering haus dan sering buang air kecil", "Badan lemas", "Luka sulit sembuh",
             "Kontrol gula darah rutin", "Berat badan turun tanpa sebab", "Kesemutan di kaki"]
KELUHAN_U = ["Demam sejak 3 hari", "Batuk pilek lebih dari seminggu", "Nyeri perut bagian atas", "Mual dan muntah",
             "Diare sejak kemarin", "Sakit tenggorokan", "Nyeri sendi", "Gatal dan ruam di kulit", "Sesak napas ringan",
             "Nyeri punggung", "Sakit kepala sebelah", "Mata merah dan berair", "Nyeri saat buang air kecil",
             "Telinga terasa penuh", "Sakit gigi", "Badan pegal dan lemas", "Pusing berputar", "Nafsu makan menurun",
             "Pemeriksaan kesehatan rutin", "Kontrol setelah perawatan", "Perut kembung", "Sulit tidur",
             "Batuk berdahak", "Hidung tersumbat", "Nyeri otot setelah aktivitas"]
CATATAN = ["Istirahat cukup dan banyak minum air putih", "Kontrol ulang 1 minggu lagi", "Kontrol ulang 2 minggu lagi",
           "Hindari makanan pedas dan berlemak", "Kurangi garam dan makanan manis", "Lanjutkan obat sesuai aturan",
           "Segera kembali jika keluhan memburuk", "Dianjurkan olahraga ringan teratur", "Cek laboratorium bulan depan",
           "Hindari minuman dingin dan gorengan", "Konsumsi obat sampai habis", "Pantau tekanan darah di rumah",
           "Pantau gula darah mandiri", "Rujuk ke dokter spesialis bila tidak membaik", "Jaga kebersihan dan cuci tangan"]
ATURAN = ["3 kali sehari sesudah makan", "2 kali sehari sesudah makan", "1 kali sehari pagi hari",
          "3 kali sehari sebelum makan", "1 kali sehari malam hari", "2 kali sehari sebelum makan",
          "Bila perlu saat nyeri", "4 kali sehari sesudah makan", "1 kali sehari sesudah makan",
          "Bila perlu saat demam", "2 kali sehari pagi dan malam"]
cum_aturan = pilih_kumulatif([18, 20, 14, 6, 6, 4, 8, 3, 8, 5, 5])
ATURAN_KHUSUS = {
    "tube": ["Oleskan tipis 2 kali sehari", "Oleskan tipis 3 kali sehari", "Oleskan tipis sesudah mandi"],
    "botol": ["Teteskan 2 tetes 3 kali sehari", "Teteskan 2 tetes 4 kali sehari", "Teteskan 1 tetes 2 kali sehari"],
    "pen": ["Suntikkan 1 kali sehari sesuai anjuran dokter", "Suntikkan malam hari sesuai anjuran dokter"],
    "sachet": ["Larutkan dalam segelas air, minum setiap kali diare", "Larutkan dalam segelas air, 3 kali sehari"],
}
JUMLAH = [3, 5, 6, 10, 14, 15, 20, 21, 28, 30, 60]
cum_jumlah = pilih_kumulatif([4, 6, 8, 12, 10, 10, 10, 8, 6, 10, 4])
cum_item = pilih_kumulatif([20, 30, 25, 15, 10])
JAM = list(range(7, 21))
cum_jam = pilih_kumulatif([3, 8, 12, 13, 12, 6, 7, 10, 10, 9, 7, 5, 3, 1])
METODE = ["tunai", "transfer", "kartu", "asuransi"]
cum_metode = pilih_kumulatif([35, 30, 15, 20])

# jumlah kunjungan per hari: tumbuh dari waktu ke waktu, hari Minggu sepi, ada noise
bobot_hari = []
for d in range(N_HARI):
    b = (0.45 + 1.2 * d / N_HARI) * (0.25 if HARI_MINGGU[d] == 6 else 0.8 if HARI_MINGGU[d] == 5 else 1.0)
    bobot_hari.append(b * (0.9 + 0.2 * rnd()))
tot_b = sum(bobot_hari)
cnt = [int(N_REKAM * b / tot_b) for b in bobot_hari]
sisa = N_REKAM - sum(cnt)
for _ in range(sisa):
    cnt[int(rnd() * N_HARI)] += 1

fr, wr = tulis("rekam_medis")
fs, ws = tulis("resep")
fd, wd = tulis("detail_resep")
fb, wb = tulis("pembayaran")

rid = rsp = rdt = 0
faktor_cache = [1.0 / (1.0 + 0.04 * ((N_HARI - 1 - d) / 365.0)) for d in range(N_HARI)]
NULL = "\\N"
last_print = time.time()
for d in range(N_HARI):
    n = cnt[d]
    if n == 0:
        continue
    batas_reg = nreg[d]
    jam_list = [JAM[ambil(cum_jam)] for _ in range(n)]
    detik = sorted(j * 3600 + int(rnd() * 3600) for j in jam_list)
    tgl = TGL[d]
    fk = faktor_cache[d]
    baru = d >= N_HARI - 3
    gunakan_aktif = d >= HARI_BATAS_DOKTER_AKTIF
    for t in detik:
        rid += 1
        if rnd() < 0.40:
            # pasien langganan (penyakit kronis, kontrol rutin): kira-kira 1 dari 7 pasien
            pas = 7 * int(batas_reg / 7.0 * rnd()) + 7
            if pas > batas_reg:
                pas = batas_reg
        else:
            pas = int(batas_reg * rnd()) + 1
        if gunakan_aktif:
            dk = aktif_idx[ambil(cum_dok_aktif)]
        else:
            dk = ambil(cum_dok_semua)
        if rnd() < 0.82:
            dg = ambil(cum_real)
        else:
            dg = n_real + int((N_DIAGNOSA - n_real) * (rnd() ** 1.4))
        grup = DIAG_GRUP[dg]
        if grup == "H":
            sis = gauss(158, 18)
            dia = gauss(98, 10)
            gula = gauss(110, 22)
            keluhan = R.choice(KELUHAN_H)
        elif grup == "D":
            sis = gauss(130, 15)
            dia = gauss(82, 9)
            gula = gauss(225, 55)
            keluhan = R.choice(KELUHAN_D)
        else:
            sis = gauss(122, 13)
            dia = gauss(78, 9)
            gula = gauss(98, 16) if rnd() > 0.03 else gauss(160, 40)
            keluhan = R.choice(KELUHAN_U)
        sis = int(min(260, max(70, sis)))
        dia = int(min(150, max(40, dia)))
        if sis < dia + 15:
            sis = dia + 15 + int(rnd() * 25)
        gula = int(min(600, max(40, gula)))
        x = rnd()
        if baru:
            status = "menunggu" if x < 0.25 else ("dibatalkan" if x < 0.30 else "selesai")
        else:
            status = "dibatalkan" if x < 0.05 else "selesai"
        wkt = tgl + " " + HMS[t]
        wr.writerow([rid, pas, dk + 1, dg + 1, wkt, sis, dia, gula, keluhan, status,
                     NULL if rnd() < 0.55 else R.choice(CATATAN)])
        # tagihan konsultasi dan obat (salinan harga pada hari kunjungan)
        if status == "dibatalkan":
            biaya_k = 0
            biaya_o = 0
        else:
            biaya_k = int(round(dokter_tarif[dk] * fk / 5000.0)) * 5000
            biaya_o = 0
        if status == "selesai" and rnd() < 0.62:
            rsp += 1
            y = rnd()
            if baru:
                st_resep = "diterbitkan" if y < 0.6 else "diambil"
            else:
                st_resep = "diambil" if y < 0.90 else ("dibatalkan" if y < 0.95 else "diterbitkan")
            ws.writerow([rsp, rid, tgl, st_resep])
            k = ambil(cum_item) + 1
            dipakai = set()
            while len(dipakai) < k:
                o = ambil(cum_obat)
                if o in dipakai:
                    continue
                dipakai.add(o)
                rdt += 1
                sat = obat_satuan[o]
                if sat in ("tube", "botol", "pen"):
                    jml = R.choice([1, 1, 1, 2, 3])
                elif sat == "sachet":
                    jml = R.choice([5, 10, 10, 15, 20])
                else:
                    jml = JUMLAH[ambil(cum_jumlah)]
                hs = max(100, int(round(obat_harga[o] * fk / 100.0)) * 100)
                wd.writerow([rdt, rsp, o + 1, jml, hs,
                             R.choice(ATURAN_KHUSUS[sat]) if sat in ATURAN_KHUSUS else ATURAN[ambil(cum_aturan)]])
                if st_resep != "dibatalkan":
                    biaya_o += jml * hs
        total = biaya_k + biaya_o
        if status == "dibatalkan":
            st_bayar = "dibatalkan"
            tgl_bayar = NULL
        elif status == "menunggu":
            st_bayar = "belum_lunas"
            tgl_bayar = NULL
        else:
            peluang_lunas = 0.80 if d >= N_HARI - 14 else 0.985
            if rnd() < peluang_lunas:
                st_bayar = "lunas"
                ts = min(t + int(600 + rnd() * 10200), 86399)
                tgl_bayar = tgl + " " + HMS[ts]
            else:
                st_bayar = "belum_lunas"
                tgl_bayar = NULL
        wb.writerow([rid, rid, KASIR_IDS[int(rnd() * 20)], biaya_k, biaya_o, total, METODE[ambil(cum_metode)],
                     st_bayar, tgl_bayar])
    if time.time() - last_print > 20:
        last_print = time.time()
        print("  progres: %d/%d rekam medis (%.0f%%), %.0f detik" % (rid, N_REKAM, 100.0 * rid / N_REKAM,
                                                                     time.time() - T0), flush=True)
for fh in (fr, fs, fd, fb):
    fh.close()

selesai = time.time() - T0
ringkas = [
    "Waktu pembuatan data : %.1f detik (%.1f menit)" % (selesai, selesai / 60),
    "spesialisasi : %d" % len(SPESIALISASI), "dokter       : %d" % N_DOKTER, "diagnosa     : %d" % N_DIAGNOSA,
    "obat         : %d" % N_OBAT, "pasien       : %d" % N_PASIEN, "pengguna     : %d" % pid,
    "rekam_medis  : %d" % rid, "resep        : %d" % rsp, "detail_resep : %d" % rdt, "pembayaran   : %d" % rid,
    "seed         : %d" % args.seed,
]
open(os.path.join(args.out, "waktu_generate.txt"), "w", encoding="utf-8").write("\n".join(ringkas) + "\n")
print("\n".join(ringkas))
