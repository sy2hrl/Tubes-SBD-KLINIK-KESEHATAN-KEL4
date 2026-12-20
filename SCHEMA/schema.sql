-- schema.sql : klinik_kesehatan (MySQL 8.x, InnoDB)

DROP DATABASE IF EXISTS klinik_kesehatan;
CREATE DATABASE klinik_kesehatan
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE klinik_kesehatan;

-- 1. pasien
CREATE TABLE pasien (
  id_pasien                 INT UNSIGNED NOT NULL AUTO_INCREMENT,
  nomor_kartu_pasien        VARCHAR(20)  NOT NULL,
  nomor_ktp_terenkripsi     VARBINARY(255) NOT NULL,
  nomor_ktp_hash            CHAR(64)     NOT NULL,
  nama_pasien               VARCHAR(100) NOT NULL,
  tanggal_lahir             DATE         NOT NULL,
  jenis_kelamin             ENUM('Laki-laki','Perempuan') NOT NULL,
  alamat_lengkap            VARCHAR(255) NOT NULL,
  kota_domisili             VARCHAR(60)  NOT NULL,
  golongan_darah            ENUM('A','B','AB','O') NOT NULL,
  nomor_telepon_terenkripsi VARBINARY(255) NOT NULL,
  tanggal_dibuat            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id_pasien),
  UNIQUE KEY uq_pasien_kartu (nomor_kartu_pasien),
  UNIQUE KEY uq_pasien_ktp_hash (nomor_ktp_hash)
) ENGINE=InnoDB;

-- 2. spesialisasi
CREATE TABLE spesialisasi (
  id_spesialisasi   SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  nama_spesialisasi VARCHAR(80) NOT NULL,
  PRIMARY KEY (id_spesialisasi),
  UNIQUE KEY uq_spesialisasi_nama (nama_spesialisasi)
) ENGINE=InnoDB;

-- 3. dokter
CREATE TABLE dokter (
  id_dokter                    INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_spesialisasi              SMALLINT UNSIGNED NOT NULL,
  nama_dokter                  VARCHAR(100) NOT NULL,
  nomor_surat_tanda_registrasi VARCHAR(30)  NOT NULL,
  tarif_konsultasi             DECIMAL(12,2) NOT NULL,
  status_aktif                 ENUM('aktif','nonaktif') NOT NULL DEFAULT 'aktif',
  PRIMARY KEY (id_dokter),
  UNIQUE KEY uq_dokter_str (nomor_surat_tanda_registrasi),
  CONSTRAINT fk_dokter_spesialisasi FOREIGN KEY (id_spesialisasi)
    REFERENCES spesialisasi (id_spesialisasi),
  CONSTRAINT ck_dokter_tarif CHECK (tarif_konsultasi >= 0)
) ENGINE=InnoDB;

-- 4. diagnosa
CREATE TABLE diagnosa (
  id_diagnosa   SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  kode_diagnosa VARCHAR(10)  NOT NULL,
  nama_diagnosa VARCHAR(150) NOT NULL,
  PRIMARY KEY (id_diagnosa),
  UNIQUE KEY uq_diagnosa_kode (kode_diagnosa)
) ENGINE=InnoDB;

-- 5. obat
CREATE TABLE obat (
  id_obat       SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
  kode_obat     VARCHAR(15)  NOT NULL,
  nama_obat     VARCHAR(120) NOT NULL,
  kategori_obat VARCHAR(60)  NOT NULL,
  satuan_obat   VARCHAR(20)  NOT NULL,
  harga_obat    DECIMAL(12,2) NOT NULL,
  stok_obat     INT NOT NULL DEFAULT 0,
  PRIMARY KEY (id_obat),
  UNIQUE KEY uq_obat_kode (kode_obat),
  CONSTRAINT ck_obat_harga CHECK (harga_obat >= 0),
  CONSTRAINT ck_obat_stok  CHECK (stok_obat >= 0)
) ENGINE=InnoDB;

-- 6. pengguna
CREATE TABLE pengguna (
  id_pengguna     INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_dokter       INT UNSIGNED NULL,
  nama_pengguna   VARCHAR(50)  NOT NULL,
  kata_sandi_hash VARCHAR(255) NOT NULL,
  peran_pengguna  ENUM('admin','dokter','kasir','manajer') NOT NULL,
  status_aktif    ENUM('aktif','nonaktif') NOT NULL DEFAULT 'aktif',
  tanggal_dibuat  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id_pengguna),
  UNIQUE KEY uq_pengguna_nama (nama_pengguna),
  UNIQUE KEY uq_pengguna_dokter (id_dokter),
  CONSTRAINT fk_pengguna_dokter FOREIGN KEY (id_dokter)
    REFERENCES dokter (id_dokter),
  CONSTRAINT ck_pengguna_peran_dokter CHECK (
    (peran_pengguna = 'dokter' AND id_dokter IS NOT NULL)
    OR (peran_pengguna <> 'dokter' AND id_dokter IS NULL))
) ENGINE=InnoDB;

-- 7. rekam_medis
CREATE TABLE rekam_medis (
  id_rekam_medis     INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_pasien          INT UNSIGNED NOT NULL,
  id_dokter          INT UNSIGNED NOT NULL,
  id_diagnosa        SMALLINT UNSIGNED NOT NULL,
  tanggal_kunjungan  DATETIME NOT NULL,
  tekanan_sistolik   SMALLINT UNSIGNED NOT NULL,
  tekanan_diastolik  SMALLINT UNSIGNED NOT NULL,
  kadar_gula_darah   SMALLINT UNSIGNED NOT NULL,
  keluhan_pasien     VARCHAR(255) NOT NULL,
  status_rekam_medis ENUM('menunggu','selesai','dibatalkan') NOT NULL DEFAULT 'selesai',
  catatan_dokter     VARCHAR(500) NULL,
  PRIMARY KEY (id_rekam_medis),
  CONSTRAINT fk_rekam_pasien   FOREIGN KEY (id_pasien)   REFERENCES pasien (id_pasien),
  CONSTRAINT fk_rekam_dokter   FOREIGN KEY (id_dokter)   REFERENCES dokter (id_dokter),
  CONSTRAINT fk_rekam_diagnosa FOREIGN KEY (id_diagnosa) REFERENCES diagnosa (id_diagnosa),
  CONSTRAINT ck_rekam_tekanan CHECK (
    tekanan_sistolik BETWEEN 50 AND 300
    AND tekanan_diastolik BETWEEN 30 AND 200
    AND tekanan_sistolik > tekanan_diastolik),
  CONSTRAINT ck_rekam_gula CHECK (kadar_gula_darah BETWEEN 20 AND 800)
) ENGINE=InnoDB;

-- 8. resep
CREATE TABLE resep (
  id_resep       INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_rekam_medis INT UNSIGNED NOT NULL,
  tanggal_resep  DATE NOT NULL,
  status_resep   ENUM('diterbitkan','diambil','dibatalkan') NOT NULL DEFAULT 'diterbitkan',
  PRIMARY KEY (id_resep),
  UNIQUE KEY uq_resep_rekam (id_rekam_medis),
  CONSTRAINT fk_resep_rekam FOREIGN KEY (id_rekam_medis)
    REFERENCES rekam_medis (id_rekam_medis)
) ENGINE=InnoDB;

-- 9. detail_resep
CREATE TABLE detail_resep (
  id_detail_resep INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_resep        INT UNSIGNED NOT NULL,
  id_obat         SMALLINT UNSIGNED NOT NULL,
  jumlah_obat     SMALLINT UNSIGNED NOT NULL,
  harga_satuan    DECIMAL(12,2) NOT NULL,
  aturan_pakai    VARCHAR(100) NOT NULL,
  PRIMARY KEY (id_detail_resep),
  UNIQUE KEY uq_detail_resep_obat (id_resep, id_obat),
  KEY idx_detail_obat (id_obat),
  CONSTRAINT fk_detail_resep FOREIGN KEY (id_resep) REFERENCES resep (id_resep),
  CONSTRAINT fk_detail_obat  FOREIGN KEY (id_obat)  REFERENCES obat (id_obat),
  CONSTRAINT ck_detail_jumlah CHECK (jumlah_obat > 0),
  CONSTRAINT ck_detail_harga  CHECK (harga_satuan >= 0)
) ENGINE=InnoDB;

-- 10. pembayaran
CREATE TABLE pembayaran (
  id_pembayaran      INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_rekam_medis     INT UNSIGNED NOT NULL,
  id_kasir           INT UNSIGNED NOT NULL,
  biaya_konsultasi   DECIMAL(12,2) NOT NULL,
  biaya_obat         DECIMAL(12,2) NOT NULL DEFAULT 0,
  total_tagihan      DECIMAL(12,2) NOT NULL,
  metode_pembayaran  ENUM('tunai','transfer','kartu','asuransi') NOT NULL,
  status_pembayaran  ENUM('belum_lunas','lunas','dibatalkan') NOT NULL DEFAULT 'belum_lunas',
  tanggal_pembayaran DATETIME NULL,
  PRIMARY KEY (id_pembayaran),
  UNIQUE KEY uq_pembayaran_rekam (id_rekam_medis),
  KEY idx_pembayaran_kasir (id_kasir),
  CONSTRAINT fk_pembayaran_rekam FOREIGN KEY (id_rekam_medis)
    REFERENCES rekam_medis (id_rekam_medis),
  CONSTRAINT fk_pembayaran_kasir FOREIGN KEY (id_kasir)
    REFERENCES pengguna (id_pengguna),
  CONSTRAINT ck_pembayaran_biaya CHECK (biaya_konsultasi >= 0 AND biaya_obat >= 0),
  CONSTRAINT ck_pembayaran_total CHECK (total_tagihan = biaya_konsultasi + biaya_obat)
) ENGINE=InnoDB;

-- 11. catatan_audit
CREATE TABLE catatan_audit (
  id_catatan      BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_pengguna     INT UNSIGNED NULL,
  nama_tabel      VARCHAR(64) NOT NULL,
  jenis_aksi      ENUM('INSERT','UPDATE','DELETE','LOGIN','LOGIN_GAGAL') NOT NULL,
  id_data_diubah  BIGINT UNSIGNED NULL,
  data_lama       TEXT NULL,
  data_baru       TEXT NULL,
  alamat_ip       VARCHAR(45) NULL,
  waktu_kejadian  DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id_catatan),
  KEY idx_audit_pengguna (id_pengguna),
  KEY idx_audit_waktu (waktu_kejadian),
  CONSTRAINT fk_audit_pengguna FOREIGN KEY (id_pengguna)
    REFERENCES pengguna (id_pengguna)
) ENGINE=InnoDB;

-- trigger
DELIMITER $$

CREATE TRIGGER trg_pembayaran_cek_kasir_ins
BEFORE INSERT ON pembayaran FOR EACH ROW
BEGIN
  IF (SELECT COUNT(*) FROM pengguna
      WHERE id_pengguna = NEW.id_kasir
        AND peran_pengguna = 'kasir'
        AND status_aktif = 'aktif') = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'id_kasir harus pengguna aktif berperan kasir';
  END IF;
END$$

CREATE TRIGGER trg_pembayaran_cek_kasir_upd
BEFORE UPDATE ON pembayaran FOR EACH ROW
BEGIN
  IF NEW.id_kasir <> OLD.id_kasir AND (SELECT COUNT(*) FROM pengguna
      WHERE id_pengguna = NEW.id_kasir
        AND peran_pengguna = 'kasir'
        AND status_aktif = 'aktif') = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'id_kasir harus pengguna aktif berperan kasir';
  END IF;
END$$

CREATE TRIGGER trg_audit_pembayaran_upd
AFTER UPDATE ON pembayaran FOR EACH ROW
BEGIN
  INSERT INTO catatan_audit
    (id_pengguna, nama_tabel, jenis_aksi, id_data_diubah, data_lama, data_baru, alamat_ip)
  VALUES
    (@id_pengguna_aktif, 'pembayaran', 'UPDATE', OLD.id_pembayaran,
     CONCAT('status=', OLD.status_pembayaran, ';total=', OLD.total_tagihan),
     CONCAT('status=', NEW.status_pembayaran, ';total=', NEW.total_tagihan),
     @alamat_ip_aktif);
END$$

CREATE TRIGGER trg_audit_obat_upd
AFTER UPDATE ON obat FOR EACH ROW
BEGIN
  IF OLD.harga_obat <> NEW.harga_obat OR OLD.stok_obat <> NEW.stok_obat THEN
    INSERT INTO catatan_audit
      (id_pengguna, nama_tabel, jenis_aksi, id_data_diubah, data_lama, data_baru, alamat_ip)
    VALUES
      (@id_pengguna_aktif, 'obat', 'UPDATE', OLD.id_obat,
       CONCAT('harga=', OLD.harga_obat, ';stok=', OLD.stok_obat),
       CONCAT('harga=', NEW.harga_obat, ';stok=', NEW.stok_obat),
       @alamat_ip_aktif);
  END IF;
END$$

DELIMITER ;
