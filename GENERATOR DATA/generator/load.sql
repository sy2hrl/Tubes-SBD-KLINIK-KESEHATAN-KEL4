-- load.sql : memuat CSV hasil generate.py ke klinik_kesehatan
-- Dijalankan oleh muat.py (variabel @kunci diisi dari KUNCI_ENKRIPSI)
USE klinik_kesehatan;
SET GLOBAL local_infile = 1;
SET @flush_lama = @@GLOBAL.innodb_flush_log_at_trx_commit;
SET GLOBAL innodb_flush_log_at_trx_commit = 2;
SET SESSION foreign_key_checks = 0;
SET SESSION unique_checks = 0;

SELECT 'mulai' AS tahap, NOW(3) AS waktu;

TRUNCATE TABLE catatan_audit;
TRUNCATE TABLE pembayaran;
TRUNCATE TABLE detail_resep;
TRUNCATE TABLE resep;
TRUNCATE TABLE rekam_medis;
TRUNCATE TABLE pengguna;
TRUNCATE TABLE pasien;
TRUNCATE TABLE obat;
TRUNCATE TABLE diagnosa;
TRUNCATE TABLE dokter;
TRUNCATE TABLE spesialisasi;

LOAD DATA LOCAL INFILE '__OUT__/spesialisasi.csv' INTO TABLE spesialisasi CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_spesialisasi, nama_spesialisasi);
SELECT 'spesialisasi' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM spesialisasi;

LOAD DATA LOCAL INFILE '__OUT__/dokter.csv' INTO TABLE dokter CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_dokter, id_spesialisasi, nama_dokter, nomor_surat_tanda_registrasi, tarif_konsultasi, status_aktif);
SELECT 'dokter' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM dokter;

LOAD DATA LOCAL INFILE '__OUT__/diagnosa.csv' INTO TABLE diagnosa CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_diagnosa, kode_diagnosa, nama_diagnosa);
SELECT 'diagnosa' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM diagnosa;

LOAD DATA LOCAL INFILE '__OUT__/obat.csv' INTO TABLE obat CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_obat, kode_obat, nama_obat, kategori_obat, satuan_obat, harga_obat, stok_obat);
SELECT 'obat' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM obat;

-- KTP dan telepon dienkripsi AES di dalam MySQL; hash KTP memakai SHA-256
LOAD DATA LOCAL INFILE '__OUT__/pasien.csv' INTO TABLE pasien CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_pasien, nomor_kartu_pasien, @ktp, nama_pasien, tanggal_lahir, jenis_kelamin, alamat_lengkap,
   kota_domisili, golongan_darah, @telp, tanggal_dibuat)
  SET nomor_ktp_terenkripsi = AES_ENCRYPT(@ktp, @kunci),
      nomor_ktp_hash = SHA2(@ktp, 256),
      nomor_telepon_terenkripsi = AES_ENCRYPT(@telp, @kunci);
SELECT 'pasien' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM pasien;

LOAD DATA LOCAL INFILE '__OUT__/pengguna.csv' INTO TABLE pengguna CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_pengguna, id_dokter, nama_pengguna, kata_sandi_hash, peran_pengguna, status_aktif, tanggal_dibuat);
SELECT 'pengguna' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM pengguna;

LOAD DATA LOCAL INFILE '__OUT__/rekam_medis.csv' INTO TABLE rekam_medis CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_rekam_medis, id_pasien, id_dokter, id_diagnosa, tanggal_kunjungan, tekanan_sistolik, tekanan_diastolik,
   kadar_gula_darah, keluhan_pasien, status_rekam_medis, catatan_dokter);
SELECT 'rekam_medis' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM rekam_medis;

LOAD DATA LOCAL INFILE '__OUT__/resep.csv' INTO TABLE resep CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_resep, id_rekam_medis, tanggal_resep, status_resep);
SELECT 'resep' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM resep;

LOAD DATA LOCAL INFILE '__OUT__/detail_resep.csv' INTO TABLE detail_resep CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_detail_resep, id_resep, id_obat, jumlah_obat, harga_satuan, aturan_pakai);
SELECT 'detail_resep' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM detail_resep;

LOAD DATA LOCAL INFILE '__OUT__/pembayaran.csv' INTO TABLE pembayaran CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n'
  (id_pembayaran, id_rekam_medis, id_kasir, biaya_konsultasi, biaya_obat, total_tagihan, metode_pembayaran,
   status_pembayaran, tanggal_pembayaran);
SELECT 'pembayaran' AS tabel, COUNT(*) AS baris, NOW(3) AS selesai FROM pembayaran;

SET SESSION unique_checks = 1;
SET SESSION foreign_key_checks = 1;
SET GLOBAL innodb_flush_log_at_trx_commit = @flush_lama;
SELECT 'selesai' AS tahap, NOW(3) AS waktu;
