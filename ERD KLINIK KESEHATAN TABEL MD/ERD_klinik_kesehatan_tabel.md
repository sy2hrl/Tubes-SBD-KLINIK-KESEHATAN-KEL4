# ERD klinik_kesehatan

## Tabel 1: Entitas, PK, FK, dan atribut

| Entitas | PK | FK | Atribut biasa |
| --- | --- | --- | --- |
| PASIEN | id_pasien | – | nomor_kartu_pasien (unik), nomor_ktp_terenkripsi, nomor_ktp_hash (unik), nama_pasien, tanggal_lahir, jenis_kelamin, alamat_lengkap, kota_domisili, golongan_darah, nomor_telepon_terenkripsi, tanggal_dibuat |
| SPESIALISASI | id_spesialisasi | – | nama_spesialisasi |
| DOKTER | id_dokter | id_spesialisasi → SPESIALISASI | nama_dokter, nomor_surat_tanda_registrasi, tarif_konsultasi, status_aktif |
| DIAGNOSA | id_diagnosa | – | kode_diagnosa, nama_diagnosa |
| REKAM_MEDIS | id_rekam_medis | id_pasien → PASIEN; id_dokter → DOKTER; id_diagnosa → DIAGNOSA | tanggal_kunjungan, tekanan_sistolik, tekanan_diastolik, kadar_gula_darah, keluhan_pasien, status_rekam_medis, catatan_dokter |
| RESEP | id_resep | id_rekam_medis → REKAM_MEDIS (unik) | tanggal_resep, status_resep |
| OBAT | id_obat | – | kode_obat, nama_obat, kategori_obat, satuan_obat, harga_obat, stok_obat |
| DETAIL_RESEP | id_detail_resep | id_resep → RESEP; id_obat → OBAT | jumlah_obat, harga_satuan, aturan_pakai |
| PENGGUNA | id_pengguna | id_dokter → DOKTER (unik, boleh kosong) | nama_pengguna (unik), kata_sandi_hash, peran_pengguna, status_aktif, tanggal_dibuat |
| PEMBAYARAN | id_pembayaran | id_rekam_medis → REKAM_MEDIS (unik); id_kasir → PENGGUNA | biaya_konsultasi, biaya_obat, total_tagihan, metode_pembayaran, status_pembayaran, tanggal_pembayaran |
| CATATAN_AUDIT | id_catatan | id_pengguna → PENGGUNA (boleh kosong) | nama_tabel, jenis_aksi, id_data_diubah (tanpa FK), data_lama, data_baru, alamat_ip, waktu_kejadian |

## Tabel 2: Relasi dan kardinalitas

| No | Entitas 1 | Relasi | Entitas 2 | Kard. E1 (jumlah E1 per 1 E2) | Kard. E2 (jumlah E2 per 1 E1) | Letak FK |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | PASIEN | menjalani | REKAM_MEDIS | 1..1 | 0..N | REKAM_MEDIS.id_pasien |
| 2 | REKAM_MEDIS | diperiksa oleh | DOKTER | 0..N | 1..1 | REKAM_MEDIS.id_dokter |
| 3 | DIAGNOSA | menjelaskan | REKAM_MEDIS | 1..1 | 0..N | REKAM_MEDIS.id_diagnosa |
| 4 | SPESIALISASI | menaungi | DOKTER | 1..1 | 0..N | DOKTER.id_spesialisasi |
| 5 | REKAM_MEDIS | menerbitkan | RESEP | 1..1 | 0..1 | RESEP.id_rekam_medis |
| 6 | RESEP | memuat | DETAIL_RESEP | 1..1 | 1..N | DETAIL_RESEP.id_resep |
| 7 | DETAIL_RESEP | meresepkan | OBAT | 0..N | 1..1 | DETAIL_RESEP.id_obat |
| 8 | REKAM_MEDIS | ditagih lewat | PEMBAYARAN | 1..1 | 1..1 | PEMBAYARAN.id_rekam_medis |
| 9 | PEMBAYARAN | diproses oleh | PENGGUNA | 0..N | 1..1 | PEMBAYARAN.id_kasir |
| 10 | DOKTER | memiliki akun | PENGGUNA | 0..1 | 0..1 | PENGGUNA.id_dokter |
| 11 | PENGGUNA | mencatat | CATATAN_AUDIT | 0..1 | 0..N | CATATAN_AUDIT.id_pengguna |
