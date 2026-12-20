# Tugas Besar Sistem Basis Data: Klinik Kesehatan (Kelompok 4)

Basis data `klinik_kesehatan` (MySQL 8, InnoDB): 11 tabel, sekitar 21 juta baris data sintetis
(5.000.000 rekam medis, 7.805.268 detail resep), beserta aplikasi web Flask di atasnya, uji
beban JMeter, simulasi backup-recovery, dan penerapan keamanan basis data.

Kelas IF-05-03 · Dosen pengampu: Dr. Tanzilal Mustaqim, S.Kom., M.Kom.

## Anggota

| Nama | NIM | Bagian |
|---|---|---|
| Sa'ad Syahrul Adhim Iswanto | 108072500152 | Stress test JMeter dan keamanan (Bab V, VII) |
| Muhammad Farel Fairisha Fuad | 108072500086 | Frontend dan backend aplikasi (Bab IV) |
| Sattvika Sanika Vyshalani | 108072500063 | Basis data, generator data, dan backup-recovery (Bab II, III, VI) |

## Video demo

Demo menampilkan: aplikasi berjalan, stress test JMeter (mode non-GUI), simulasi bencana dan recovery, serta uji keamanan. Durasi maksimal 10 menit.

[![Tonton video demo](gambar/02_dasbor.png)](TAUTAN_VIDEO)

Klik gambar di atas untuk memutar video (ganti `TAUTAN_VIDEO` dengan tautan video setelah diunggah).

<!-- Agar video diputar LANGSUNG di halaman README (tanpa pindah tab):
     buka README ini di GitHub, klik ikon pensil (Edit), lalu seret-jatuhkan berkas
     video (.mp4/.mov, maks ~100 MB) ke baris ini. GitHub otomatis mengubahnya jadi pemutar. -->

## Entity Relationship Diagram (ERD)

ERD notasi Chen untuk basis data `klinik_kesehatan`: 11 tabel dengan kunci primer (digarisbawahi), kunci asing (oranye), serta atribut yang dienkripsi/di-hash (mis. `nomor_ktp_terenkripsi`, `kata_sandi_hash`). Berkas sumber draw.io tersedia di `ERD/ERD_Chen_klinik_kesehatan.drawio`.

![ERD klinik_kesehatan](ERD/ERD_Chen_klinik_kesehatan.svg)

## Tampilan aplikasi

**Halaman login**

![Login](gambar/01_login.png)

**Dasbor (menu menyesuaikan peran)**

![Dasbor](gambar/02_dasbor.png)

**Rekam medis — pencarian dan paginasi**

![Rekam medis](gambar/03_rekam_medis.png)

**Form pemeriksaan — satu transaksi (rekam medis, resep, stok obat, tagihan)**

![Pemeriksaan](gambar/04_pemeriksaan.png)

**Pembayaran — kasir melunasi tagihan**

![Pembayaran](gambar/05_pembayaran.png)

**Laporan — pendapatan per bulan dan diagnosa terbanyak**

![Laporan](gambar/06_laporan.png)

## Struktur folder

| Folder | Isi | Tahap |
|---|---|---|
| `ERD/`, `ERD KLINIK KESEHATAN TABEL MD/` | ERD notasi Chen (draw.io + SVG) dan daftar tabel/kolom | 1 |
| `SCHEMA/schema.sql` | DDL: tabel, PK/FK, UNIQUE, CHECK, trigger | 1 |
| `GENERATOR DATA/generator/` | `generate.py` (buat CSV), `muat.py` + `load.sql` (muat ke MySQL), `verifikasi.sql`, bukti hasil `bukti_*.txt` | 2 |
| `app/` | Aplikasi web Flask: login per peran, CRUD, pencarian + pagination, transaksi, laporan. Lihat `app/README.md` | 3 |
| `DIAGRAM ARSITEKTUR/` | Diagram arsitektur (frontend, backend, MySQL, tempat backup) | 3 |
| `jmeter/` | Rencana uji `rencana.jmx`, pembuat data uji `buat_data_uji.py`, ringkasan hasil | 4 |
| `BACKUP/` | Skrip backup terjadwal (`skrip/`) dan rencana 3-2-1 (`RENCANA_BACKUP.md`) | 5 |
| `app/rute_demo.py` | Mode demo SQL Injection (rentan vs aman), aktif hanya saat `DEMO_SQLI=1` di localhost | 6 |
| `Laporan_Tugas_Besar_SBD_Kelompok4.docx` | Laporan lengkap 8 BAB | 1-6 |

## Menjalankan singkat

1. Buat database: jalankan `SCHEMA/schema.sql` di MySQL 8 (Laragon).
2. Buat dan muat data: `python generate.py`, lalu `python muat.py` di `GENERATOR DATA/generator/`.
3. Jalankan aplikasi: ikuti `app/README.md` (`pip install -r requirements.txt`, `python siapkan.py`, `python app.py`).
4. Uji beban: buka `jmeter/rencana.jmx` di Apache JMeter 5.6.3 (data uji dibuat ulang dengan `jmeter/buat_data_uji.py`).

## Catatan keamanan

File rahasia tidak ada di repo ini: `.env`, `akun_demo.csv`, dan kunci enkripsi KTP
(diminta saat `muat.py`/`app.py` dijalankan). CSV hasil generate dan akun uji JMeter juga tidak
disertakan karena ukurannya besar atau memuat kredensial; buat ulang dengan skrip yang tersedia.
