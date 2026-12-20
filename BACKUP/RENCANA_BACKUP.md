# Rencana Backup Database `klinik_kesehatan` (Tahap 5)

Database: MySQL 8.0.30 (Laragon), ±2,3 GB, tabel terbesar `detail_resep` ±7,8 juta baris dan `rekam_medis` ±5 juta baris.

## 1. Target RPO dan RTO

| Target | Nilai | Alasan |
|---|---|---|
| **RPO** (Recovery Point Objective, data maksimal yang boleh hilang) | **1 jam** | Klinik mencatat rekam medis, resep, dan pembayaran sepanjang hari. Kehilangan lebih dari 1 jam berarti pemeriksaan dan pembayaran pasien harus diinput ulang dari kertas. Binary log disalin setiap jam, sehingga paling banyak 1 jam perubahan yang hilang. |
| **RTO** (Recovery Time Objective, waktu maksimal sampai sistem pulih) | **1 jam** | Selama database mati, dokter tidak bisa melihat riwayat pasien dan kasir tidak bisa menerima pembayaran. Klinik masih bisa bertahan memakai catatan kertas sekitar 1 jam. |

## 2. Jadwal backup satu minggu

| Hari | Jam | Jenis | Mode | Isi | Lokasi simpan | Skrip |
|---|---|---|---|---|---|---|
| Minggu | 01:00 | **Full** | Hot | `mysqldump --single-transaction --routines --triggers --source-data=2` seluruh database | `salinan1_utama`, `salinan2_media_lain`, `salinan3_offsite` | `backup.bat` |
| Senin - Minggu | setiap jam, menit ke-30 | **Incremental** | Hot | `FLUSH BINARY LOGS`, lalu salin binlog yang belum tersalin | `binlog`, `salinan3_offsite/binlog` | `salin_binlog.bat` |

- Kedua skrip dijalankan otomatis oleh Windows Task Scheduler.
- **Incremental setiap jam** dipilih supaya RPO 1 jam terpenuhi. Full backup mingguan saja bisa kehilangan data sampai 7 hari.
- **Differential** tidak dipakai: ukuran binlog kecil dan pemulihan bisa langsung memutar binlog secara berurutan sejak full backup terakhir.
- **Hot backup**: database tetap berjalan selama backup (opsi `--single-transaction` membaca snapshot yang konsisten tanpa mengunci tabel InnoDB), karena klinik tidak boleh berhenti melayani.
- **Cold backup** tidak dipakai rutin karena mengharuskan MySQL dimatikan.
- **Rotasi**: full backup dan salinan binlog yang lebih tua dari 14 hari dihapus otomatis oleh skrip.

## 3. Pemenuhan aturan 3-2-1

| Aturan | Pemenuhan (disimulasikan dengan folder, sesuai panduan) |
|---|---|
| **3** salinan data | `salinan1_utama`, `salinan2_media_lain`, `salinan3_offsite` |
| **2** jenis media berbeda | `salinan1_utama` (disk utama) dan `salinan2_media_lain` (simulasi media lain) |
| **1** salinan di luar lokasi | `salinan3_offsite` (simulasi lokasi lain), termasuk salinan binlog |

## 4. Cara pemulihan (ringkas)

1. Restore full backup Minggu terakhir.
2. Putar ulang binlog (incremental) dengan `mysqlbinlog --start-position` (posisi dari file dump) sampai `--stop-position` tepat sebelum kesalahan (Point-In-Time Recovery).
3. Bandingkan `COUNT(*)` dan `CHECKSUM TABLE` dengan kondisi sebelum bencana.
