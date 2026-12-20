-- verifikasi.sql : bukti Tahap 2 (jumlah baris, ukuran tabel, data yatim, konsistensi, sebaran data)
USE klinik_kesehatan;

SELECT '1. JUMLAH BARIS (SELECT COUNT(*))' AS bagian;
SELECT 'spesialisasi' AS tabel, COUNT(*) AS jumlah_baris FROM spesialisasi
UNION ALL SELECT 'dokter', COUNT(*) FROM dokter
UNION ALL SELECT 'diagnosa', COUNT(*) FROM diagnosa
UNION ALL SELECT 'obat', COUNT(*) FROM obat
UNION ALL SELECT 'pasien', COUNT(*) FROM pasien
UNION ALL SELECT 'pengguna', COUNT(*) FROM pengguna
UNION ALL SELECT 'rekam_medis', COUNT(*) FROM rekam_medis
UNION ALL SELECT 'resep', COUNT(*) FROM resep
UNION ALL SELECT 'detail_resep', COUNT(*) FROM detail_resep
UNION ALL SELECT 'pembayaran', COUNT(*) FROM pembayaran
UNION ALL SELECT 'catatan_audit', COUNT(*) FROM catatan_audit;

-- MySQL 8 menyimpan statistik information_schema selama 24 jam; paksa segar agar ukuran tabel akurat
SET @s = IF(@@version LIKE '%MariaDB%', 'DO 0', 'SET SESSION information_schema_stats_expiry = 0');
PREPARE p FROM @s; EXECUTE p; DEALLOCATE PREPARE p;
ANALYZE TABLE spesialisasi, dokter, diagnosa, obat, pasien, pengguna, rekam_medis, resep, detail_resep, pembayaran, catatan_audit;

SELECT '2. UKURAN TABEL (information_schema)' AS bagian;
SELECT table_name AS tabel,
       ROUND(data_length / 1024 / 1024, 1)  AS data_mb,
       ROUND(index_length / 1024 / 1024, 1) AS indeks_mb,
       ROUND((data_length + index_length) / 1024 / 1024, 1) AS total_mb
FROM information_schema.tables
WHERE table_schema = 'klinik_kesehatan'
ORDER BY (data_length + index_length) DESC;
SELECT ROUND(SUM(data_length + index_length) / 1024 / 1024 / 1024, 2) AS total_database_gb
FROM information_schema.tables WHERE table_schema = 'klinik_kesehatan';

SELECT '3. DATA YATIM (semua harus 0)' AS bagian;
SELECT 'rekam_medis tanpa pasien' AS pemeriksaan, COUNT(*) AS jumlah FROM rekam_medis r LEFT JOIN pasien p ON p.id_pasien = r.id_pasien WHERE p.id_pasien IS NULL
UNION ALL SELECT 'rekam_medis tanpa dokter', COUNT(*) FROM rekam_medis r LEFT JOIN dokter d ON d.id_dokter = r.id_dokter WHERE d.id_dokter IS NULL
UNION ALL SELECT 'rekam_medis tanpa diagnosa', COUNT(*) FROM rekam_medis r LEFT JOIN diagnosa g ON g.id_diagnosa = r.id_diagnosa WHERE g.id_diagnosa IS NULL
UNION ALL SELECT 'dokter tanpa spesialisasi', COUNT(*) FROM dokter d LEFT JOIN spesialisasi s ON s.id_spesialisasi = d.id_spesialisasi WHERE s.id_spesialisasi IS NULL
UNION ALL SELECT 'resep tanpa rekam_medis', COUNT(*) FROM resep r LEFT JOIN rekam_medis m ON m.id_rekam_medis = r.id_rekam_medis WHERE m.id_rekam_medis IS NULL
UNION ALL SELECT 'detail_resep tanpa resep', COUNT(*) FROM detail_resep x LEFT JOIN resep r ON r.id_resep = x.id_resep WHERE r.id_resep IS NULL
UNION ALL SELECT 'detail_resep tanpa obat', COUNT(*) FROM detail_resep x LEFT JOIN obat o ON o.id_obat = x.id_obat WHERE o.id_obat IS NULL
UNION ALL SELECT 'pembayaran tanpa rekam_medis', COUNT(*) FROM pembayaran b LEFT JOIN rekam_medis m ON m.id_rekam_medis = b.id_rekam_medis WHERE m.id_rekam_medis IS NULL
UNION ALL SELECT 'pembayaran tanpa kasir', COUNT(*) FROM pembayaran b LEFT JOIN pengguna u ON u.id_pengguna = b.id_kasir WHERE u.id_pengguna IS NULL
UNION ALL SELECT 'pengguna dokter tanpa dokter', COUNT(*) FROM pengguna u LEFT JOIN dokter d ON d.id_dokter = u.id_dokter WHERE u.id_dokter IS NOT NULL AND d.id_dokter IS NULL;

SELECT '4. KONSISTENSI DATA (semua harus 0, kecuali dicatat lain)' AS bagian;
SELECT 'pembayaran dengan total salah' AS pemeriksaan, COUNT(*) AS jumlah FROM pembayaran WHERE total_tagihan <> biaya_konsultasi + biaya_obat
UNION ALL SELECT 'pembayaran dengan kasir bukan berperan kasir', COUNT(*) FROM pembayaran b JOIN pengguna u ON u.id_pengguna = b.id_kasir WHERE u.peran_pengguna <> 'kasir'
UNION ALL SELECT 'resep tanpa baris detail', COUNT(*) FROM resep r LEFT JOIN detail_resep x ON x.id_resep = r.id_resep WHERE x.id_resep IS NULL
UNION ALL SELECT 'kunjungan sebelum pasien terdaftar', COUNT(*) FROM rekam_medis m JOIN pasien p ON p.id_pasien = m.id_pasien WHERE DATE(m.tanggal_kunjungan) < DATE(p.tanggal_dibuat)
UNION ALL SELECT 'lunas tetapi tanggal bayar kosong', COUNT(*) FROM pembayaran WHERE status_pembayaran = 'lunas' AND tanggal_pembayaran IS NULL
UNION ALL SELECT 'jumlah pembayaran dikurangi jumlah rekam_medis', (SELECT COUNT(*) FROM pembayaran) - (SELECT COUNT(*) FROM rekam_medis);

SELECT '4b. KEUNIKAN DATA (semua harus 0, karena pemuatan massal mematikan unique_checks)' AS bagian;
SELECT 'duplikat nomor_kartu_pasien' AS pemeriksaan, COUNT(*) - COUNT(DISTINCT nomor_kartu_pasien) AS jumlah FROM pasien
UNION ALL SELECT 'duplikat nomor_ktp_hash', COUNT(*) - COUNT(DISTINCT nomor_ktp_hash) FROM pasien
UNION ALL SELECT 'duplikat nomor STR dokter', COUNT(*) - COUNT(DISTINCT nomor_surat_tanda_registrasi) FROM dokter
UNION ALL SELECT 'duplikat kode_diagnosa', COUNT(*) - COUNT(DISTINCT kode_diagnosa) FROM diagnosa
UNION ALL SELECT 'duplikat kode_obat', COUNT(*) - COUNT(DISTINCT kode_obat) FROM obat
UNION ALL SELECT 'duplikat nama_pengguna', COUNT(*) - COUNT(DISTINCT nama_pengguna) FROM pengguna
UNION ALL SELECT 'duplikat resep per rekam_medis', COUNT(*) - COUNT(DISTINCT id_rekam_medis) FROM resep
UNION ALL SELECT 'duplikat pembayaran per rekam_medis', COUNT(*) - COUNT(DISTINCT id_rekam_medis) FROM pembayaran
UNION ALL SELECT 'obat ganda dalam satu resep', COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT id_resep, id_obat FROM detail_resep) t) FROM detail_resep;

SELECT '5. SEBARAN DATA (tidak seragam)' AS bagian;
SELECT 'Kunjungan per tahun' AS judul;
SELECT YEAR(tanggal_kunjungan) AS tahun, COUNT(*) AS jumlah_kunjungan FROM rekam_medis GROUP BY tahun ORDER BY tahun;
SELECT 'Status rekam medis' AS judul;
SELECT status_rekam_medis, COUNT(*) AS jumlah, ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM rekam_medis), 2) AS persen FROM rekam_medis GROUP BY status_rekam_medis;
SELECT '10 diagnosa terbanyak' AS judul;
SELECT g.kode_diagnosa, g.nama_diagnosa, COUNT(*) AS jumlah FROM rekam_medis m JOIN diagnosa g ON g.id_diagnosa = m.id_diagnosa GROUP BY g.id_diagnosa ORDER BY jumlah DESC LIMIT 10;
SELECT '5 dokter paling ramai dan 5 dokter paling sepi (dari yang punya kunjungan)' AS judul;
(SELECT id_dokter, COUNT(*) AS jumlah FROM rekam_medis GROUP BY id_dokter ORDER BY jumlah DESC LIMIT 5)
UNION ALL
(SELECT id_dokter, COUNT(*) AS jumlah FROM rekam_medis GROUP BY id_dokter ORDER BY jumlah ASC LIMIT 5);
SELECT 'Jumlah kunjungan per pasien (kelompok)' AS judul;
SELECT CASE WHEN n IS NULL THEN '0 kunjungan' WHEN n <= 5 THEN '1-5' WHEN n <= 20 THEN '6-20' WHEN n <= 50 THEN '21-50' ELSE 'lebih dari 50' END AS kelompok,
       COUNT(*) AS jumlah_pasien
FROM (SELECT p.id_pasien, k.n FROM pasien p LEFT JOIN (SELECT id_pasien, COUNT(*) AS n FROM rekam_medis GROUP BY id_pasien) k ON k.id_pasien = p.id_pasien) t
GROUP BY kelompok ORDER BY MIN(COALESCE(n, 0));
SELECT 'Metode dan status pembayaran' AS judul;
SELECT metode_pembayaran, status_pembayaran, COUNT(*) AS jumlah FROM pembayaran GROUP BY metode_pembayaran, status_pembayaran ORDER BY metode_pembayaran, status_pembayaran;
SELECT 'Tekanan darah dan gula darah rata-rata per kelompok diagnosa' AS judul;
SELECT CASE WHEN g.kode_diagnosa IN ('I10','I20.9','I11.9') THEN 'hipertensi' WHEN g.kode_diagnosa IN ('E11.9','E11.65') THEN 'diabetes' ELSE 'lainnya' END AS kelompok,
       ROUND(AVG(m.tekanan_sistolik), 1) AS rata_sistolik, ROUND(AVG(m.kadar_gula_darah), 1) AS rata_gula
FROM rekam_medis m JOIN diagnosa g ON g.id_diagnosa = m.id_diagnosa GROUP BY kelompok;

SELECT '6. BUKTI ENKRIPSI DAN HASH (3 baris pasien, tanpa menampilkan nilai asli)' AS bagian;
SELECT id_pasien, HEX(nomor_ktp_terenkripsi) AS ktp_terenkripsi_hex, nomor_ktp_hash FROM pasien ORDER BY id_pasien LIMIT 3;
