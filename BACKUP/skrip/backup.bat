@echo off
REM ============================================================
REM  Backup otomatis database klinik_kesehatan (Tahap 5)
REM  1. Full backup (hot) dengan mysqldump
REM  2. Salin ke 3 folder (aturan 3-2-1)
REM  3. Tutup binlog aktif lalu salin binlog (backup perubahan)
REM  4. Rotasi: hapus full backup lebih tua dari 14 hari
REM  Dijadwalkan lewat Windows Task Scheduler (setiap Minggu 01:00)
REM ============================================================
setlocal

set "MYSQL_BIN=C:\laragon\bin\mysql\mysql-8.0.30-winx64\bin"
set "DATADIR=C:\laragon\data\mysql-8"
set "DB=klinik_kesehatan"
set "USER_DB=root"
REM  Folder BACKUP = satu tingkat di atas folder skrip ini
for %%I in ("%~dp0..") do set "BASE=%%~fI"
set "LOG=%BASE%\simulasi\log_backup.txt"
set "SIMPAN_HARI=14"

for /f %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set "STAMP=%%T"
set "FILE=full_%STAMP%.sql"

echo [%date% %time%] SKRIP BACKUP mulai: %FILE% >> "%LOG%"

REM ---- 1. Full backup (hot backup, tidak mengunci tabel InnoDB) ----
"%MYSQL_BIN%\mysqldump.exe" -u %USER_DB% --single-transaction --routines --triggers --source-data=2 ^
  --result-file="%BASE%\salinan1_utama\%FILE%" %DB%
if errorlevel 1 (
  echo [%date% %time%] GAGAL: mysqldump error >> "%LOG%"
  del "%BASE%\salinan1_utama\%FILE%" 2>nul
  exit /b 1
)
REM  Pastikan file dump lengkap (baris terakhir mysqldump: "-- Dump completed on ...")
powershell -NoProfile -Command "if ((Get-Content -Tail 1 '%BASE%\salinan1_utama\%FILE%') -notmatch 'Dump completed') { exit 1 }"
if errorlevel 1 (
  echo [%date% %time%] GAGAL: file %FILE% tidak lengkap, dihapus dan tidak disalin >> "%LOG%"
  del "%BASE%\salinan1_utama\%FILE%" 2>nul
  exit /b 1
)

REM ---- 2. Salin ke 2 folder lain (3 salinan, 2 media, 1 offsite) ----
copy /Y "%BASE%\salinan1_utama\%FILE%" "%BASE%\salinan2_media_lain\" >nul
copy /Y "%BASE%\salinan1_utama\%FILE%" "%BASE%\salinan3_offsite\" >nul

REM ---- 3. Backup perubahan: tutup binlog aktif, salin binlog 7 hari terakhir yang belum ada ----
"%MYSQL_BIN%\mysql.exe" -u %USER_DB% -e "FLUSH BINARY LOGS;"
robocopy "%DATADIR%" "%BASE%\binlog" binlog.0* /MAXAGE:7 /XO /NJH /NJS /NP /NDL >nul

REM ---- 4. Rotasi: hapus full backup lebih tua dari %SIMPAN_HARI% hari ----
for %%D in (salinan1_utama salinan2_media_lain salinan3_offsite) do (
  forfiles /p "%BASE%\%%D" /m full_*.sql /d -%SIMPAN_HARI% /c "cmd /c del @path" 2>nul
)

for %%S in ("%BASE%\salinan1_utama\%FILE%") do set "UKURAN=%%~zS"
echo [%date% %time%] SKRIP BACKUP selesai: %FILE% (%UKURAN% byte) disalin ke 3 folder, binlog disalin, rotasi %SIMPAN_HARI% hari >> "%LOG%"
echo Backup selesai: %FILE% (%UKURAN% byte)
endlocal
