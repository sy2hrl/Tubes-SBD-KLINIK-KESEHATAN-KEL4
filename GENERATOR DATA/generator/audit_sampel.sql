-- Mengisi catatan_audit lewat trigger yang sudah ada (bukan data buatan): restock obat, penyesuaian harga, pelunasan tagihan.
-- Aman dijalankan lebih dari sekali: bila catatan_audit sudah berisi, tidak ada yang diubah.
USE klinik_kesehatan;

SET @kosong = (SELECT COUNT(*) = 0 FROM catatan_audit);
SET @id_pengguna_aktif = (SELECT MIN(id_pengguna) FROM pengguna WHERE peran_pengguna = 'admin');
SET @alamat_ip_aktif = '127.0.0.1';

-- 1. restock semua obat (+100 stok)
UPDATE obat SET stok_obat = stok_obat + 100 WHERE @kosong = 1;

-- 2. penyesuaian harga 1.000 obat pertama (naik 2 persen, dibulatkan ke ratusan)
UPDATE obat SET harga_obat = ROUND(harga_obat * 1.02, -2) WHERE @kosong = 1 AND id_obat <= 1000 AND ROUND(harga_obat * 1.02, -2) <> harga_obat;

-- 3. pelunasan tagihan lama yang belum lunas (kunjungan selesai), paling lama dulu
UPDATE pembayaran p
JOIN (SELECT pb.id_pembayaran
        FROM pembayaran pb JOIN rekam_medis r ON r.id_rekam_medis = pb.id_rekam_medis
       WHERE @kosong = 1 AND pb.status_pembayaran = 'belum_lunas' AND r.status_rekam_medis = 'selesai'
       ORDER BY pb.id_pembayaran LIMIT 3500) x ON x.id_pembayaran = p.id_pembayaran
JOIN rekam_medis r2 ON r2.id_rekam_medis = p.id_rekam_medis
SET p.status_pembayaran = 'lunas', p.tanggal_pembayaran = r2.tanggal_kunjungan + INTERVAL 2 HOUR;

SELECT 'CATATAN AUDIT SETELAH PENGISIAN' AS bagian;
SELECT nama_tabel, jenis_aksi, COUNT(*) AS jumlah FROM catatan_audit GROUP BY nama_tabel, jenis_aksi;
SELECT COUNT(*) AS total_catatan_audit, MIN(waktu_kejadian) AS paling_awal, MAX(waktu_kejadian) AS paling_akhir FROM catatan_audit;
SELECT id_catatan, id_pengguna, nama_tabel, jenis_aksi, id_data_diubah, data_lama, data_baru, alamat_ip FROM catatan_audit ORDER BY id_catatan LIMIT 3;
SELECT 'lunas tetapi tanggal bayar kosong (harus 0)' AS pemeriksaan, COUNT(*) AS jumlah FROM pembayaran WHERE status_pembayaran = 'lunas' AND tanggal_pembayaran IS NULL;
