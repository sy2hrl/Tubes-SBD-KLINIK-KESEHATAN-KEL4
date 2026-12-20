@echo off
REM ============================================================
REM  Backup incremental klinik_kesehatan (Tahap 5)
REM  1. Tutup binlog aktif (FLUSH BINARY LOGS)
REM  2. Salin binlog yang belum ada ke 2 folder
REM  3. Rotasi: hapus salinan binlog lebih tua dari 14 hari
REM  Dijadwalkan lewat Windows Task Scheduler (setiap 1 jam)
REM  Tujuan: data yang hilang paling banyak 1 jam (RPO 1 jam)
REM ============================================================
setlocal

set "MYSQL_BIN=C:\laragon\bin\mysql\mysql-8.0.30-winx64\bin"
set "DATADIR=C:\laragon\data\mysql-8"
set "USER_DB=root"
for %%I in ("%~dp0..") do set "BASE=%%~fI"
set "LOG=%BASE%\simulasi\log_binlog.txt"
set "SIMPAN_HARI=14"

REM ---- 1. Tutup binlog aktif supaya isinya bisa disalin utuh ----
"%MYSQL_BIN%\mysql.exe" -u %USER_DB% -e "FLUSH BINARY LOGS;"
if errorlevel 1 (
  echo [%date% %time%] GAGAL: MySQL tidak bisa dihubungi >> "%LOG%"
  exit /b 1
)

REM ---- 2. Salin binlog (robocopy: kode 8 ke atas = gagal) ----
for %%D in ("%BASE%\binlog" "%BASE%\salinan3_offsite\binlog") do (
  robocopy "%DATADIR%" "%%~D" binlog.0* /MAXAGE:7 /XO /R:2 /W:5 /NJH /NJS /NP /NDL >nul
  if errorlevel 8 (
    echo [%date% %time%] GAGAL: salin binlog ke %%~D >> "%LOG%"
    exit /b 1
  )
)

REM ---- 3. Rotasi salinan binlog ----
for %%D in ("%BASE%\binlog" "%BASE%\salinan3_offsite\binlog") do (
  forfiles /p "%%~D" /m binlog.0* /d -%SIMPAN_HARI% /c "cmd /c del @path" >nul 2>nul
)

echo [%date% %time%] SALIN BINLOG selesai: binlog, salinan3_offsite\binlog >> "%LOG%"
echo Salin binlog selesai
endlocal
exit /b 0
