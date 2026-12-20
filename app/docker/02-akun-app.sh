#!/bin/sh
# Dijalankan otomatis oleh image MySQL saat volume database masih kosong.
# Membuat akun aplikasi app_klinik (bukan root) dengan hak minimal.
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<SQL
CREATE USER IF NOT EXISTS 'app_klinik'@'%' IDENTIFIED BY '${APP_DB_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE ON klinik_kesehatan.* TO 'app_klinik'@'%';
SQL
