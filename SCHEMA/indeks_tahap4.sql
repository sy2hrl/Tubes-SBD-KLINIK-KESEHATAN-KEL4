-- indeks_tahap4.sql : indeks hasil optimasi Tahap 4, dijalankan sekali SETELAH data dimuat.
-- Mempercepat pencarian rekam medis menurut tanggal (dipakai app/rute_rekam.py).
USE klinik_kesehatan;
CREATE INDEX idx_rekam_tanggal ON rekam_medis (tanggal_kunjungan);
