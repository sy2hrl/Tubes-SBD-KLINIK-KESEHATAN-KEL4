# Aplikasi Klinik Kesehatan (Tahap 3)

Flask + HTML/JS di atas MySQL 8 (`klinik_kesehatan`, 5 juta rekam medis). Login per peran, CRUD, pencarian dengan pagination,
satu transaksi multi-tabel, dan halaman laporan.

## Menjalankan (Windows, Laragon)

1. Pastikan MySQL Laragon menyala dan data sudah dimuat (Tahap 1 dan 2), lalu jalankan `SCHEMA/indeks_tahap4.sql` sekali
   (indeks tanggal untuk pencarian rekam medis).
2. Di folder `app`:
   ```
   pip install -r requirements.txt
   python siapkan.py
   python app.py
   ```
   - `siapkan.py` (sekali saja): membuat akun MySQL non-root `app_klinik` (hak SELECT/INSERT/UPDATE/DELETE), menulis `.env`,
     dan mengganti placeholder `BELUM_DISET` dengan hash bcrypt. Kata sandi awal semua akun ada di `akun_demo.csv`.
   - `app.py` meminta **kunci enkripsi kelompok** (sama dengan yang dipakai `muat.py`). Boleh juga lewat variabel lingkungan
     `KUNCI_ENKRIPSI`. Bila kunci salah, aplikasi berhenti dengan pesan jelas.
3. Buka http://127.0.0.1:5000 (beranda), lalu klik **Login**

`.env` dan `akun_demo.csv` tidak ikut Git (ada di `.gitignore`). Kunci enkripsi tidak pernah ditulis ke file.

## Peran dan hak akses

| Peran | Halaman |
|---|---|
| admin | Pasien (CRUD), Obat (CRUD), Rekam Medis (baca), Pembayaran (baca), Laporan, Jejak Audit |
| dokter | Pasien (baca, KTP disamarkan), Obat (baca), Rekam Medis milik sendiri, **Pemeriksaan Baru** (transaksi) |
| kasir | Pasien (tambah/ubah, KTP utuh), Pembayaran (lunasi tagihan) |
| manajer | Rekam Medis (baca), Laporan, Jejak Audit |

## Pemetaan ke syarat Panduan (Tahap 3)

| Syarat | Lokasi |
|---|---|
| Login per peran | `rute_auth.py`, `keamanan.py` (bcrypt, kunci sementara setelah 5 kali gagal, CSRF) |
| CRUD >= 2 tabel | `rute_pasien.py`, `rute_obat.py` (+ pelunasan di `rute_pembayaran.py`) |
| Pencarian/filter + pagination di tabel besar | `rute_rekam.py` fungsi `daftar` (filter kartu, nama, dokter, diagnosa, status, tanggal) |
| Satu fitur transaksi multi-tabel | `rute_rekam.py` fungsi `_simpan`: rekam_medis + resep + detail_resep + stok obat + pembayaran |
| Satu halaman laporan/agregasi | `rute_laporan.py` (4 laporan GROUP BY di jutaan baris, waktu query ditampilkan) |
| Diagram arsitektur (frontend, backend, MySQL, tempat backup) | `docs/arsitektur.png` |

## Halaman depan (beranda publik)

`/beranda` adalah halaman depan klinik untuk umum (pengunjung `/` yang belum login diarahkan ke sini). Satu-satunya tombol
"Login" di header membuka `/login`, halaman terpisah berisi form nama pengguna dan kata sandi. Bagian "Layanan Spesialis" dibaca langsung dari
tabel `spesialisasi` LEFT JOIN `dokter` (jumlah dokter aktif per spesialisasi).
Bila database belum menyala, beranda tetap tampil tanpa daftar itu.

Tampilan mengikuti `DESIGN.md` (gaya situs rumah sakit: Poppins + Inter, warna teal). Foto dari Unsplash (`static/img/SUMBER.txt`),
font berlisensi OFL (`static/fonts/LISENSI-FONT.txt`).

## Diagram arsitektur

![Arsitektur](docs/arsitektur.png)

(Sumber yang bisa diedit: `docs/Arsitektur_klinik_kesehatan.drawio`, buka di draw.io.)

## Docker (opsional, belum diuji)

`Dockerfile` dan `docker-compose.yml` adalah kerangka untuk MySQL 8 + aplikasi. Jalur yang sudah diuji adalah Laragon di atas.
Susunan compose sudah diperiksa dengan `docker compose config`, tetapi container-nya belum pernah dijalankan.

1. Salin `.env.contoh` menjadi `.env`, lalu isi `DB_ROOT_PASSWORD`, `DB_PASSWORD`, dan `SECRET_KEY`.
2. Di PowerShell, dari folder `app`: `$env:KUNCI_ENKRIPSI = "kunci-anda"` lalu `docker compose up -d --build`.
   MySQL memuat `../SCHEMA/schema.sql` dan membuat akun `app_klinik@'%'` (`docker/02-akun-app.sh`) secara otomatis;
   aplikasi menunggu sampai MySQL siap.
3. Muat data dari terminal yang sama (butuh `mysql` client dan CSV hasil `generate.py`):
   `$env:MYSQL_PWD = "kata-sandi-root"` lalu `python "../GENERATOR DATA/generator/muat.py" --port 3307`.
4. Jalankan `../SCHEMA/indeks_tahap4.sql` di MySQL port 3307.
5. Buat akun login: `python siapkan.py --port 3307 --host-akun %`, lalu buka http://127.0.0.1:5000.

## Catatan desain yang perlu dipahami

- **Transaksi pemeriksaan**: `SELECT ... FOR UPDATE` mengunci baris obat, stok dicek, lalu dikurangi. Obat diproses urut menurut kode
  agar dua dokter tidak saling mengunci (deadlock). Bila apa pun gagal, `ROLLBACK` membatalkan semuanya.
- **Pagination**: `LIMIT 21 OFFSET ...` (21 baris untuk tahu ada halaman berikut tanpa `COUNT(*)` di 5 juta baris). Halaman dibatasi 500.
- **Indeks tanggal** `idx_rekam_tanggal` ditambahkan di Tahap 4 setelah ada bukti `EXPLAIN` sebelum dan sesudah, jadi dipisah
  dari `schema.sql` (`SCHEMA/indeks_tahap4.sql`). Laporan agregasi tetap membaca jutaan baris sehingga terasa lebih lambat.
- **Audit**: trigger database mencatat UPDATE `obat` dan `pembayaran`; aplikasi mencatat INSERT/DELETE pasien/obat serta LOGIN,
  LOGIN_GAGAL. Variabel sesi `@id_pengguna_aktif` dan `@alamat_ip_aktif` diisi tiap permintaan agar trigger tahu pelakunya.
- Semua query memakai parameter `%s`. Demo SQL injection (kasus rentan sengaja, Tahap 6) ada di `rute_demo.py`
  dan hanya aktif bila `DEMO_SQLI=1`.

## Pengujian

`python uji_app.py` (butuh `KUNCI_ENKRIPSI` dan `akun_demo.csv`) menjalankan 113 pemeriksaan otomatis: login, RBAC, CRUD, enkripsi KTP,
pencarian, transaksi + rollback, balapan dua dokter memperebutkan stok, laporan, audit, dan keamanan dasar.
