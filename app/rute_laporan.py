"""Laporan agregasi (tabel besar) dan jejak audit."""
from datetime import date

from flask import Blueprint, abort, jsonify, render_template, request

from basisdata import semua, ukur
from keamanan import peran_wajib

bp = Blueprint("laporan", __name__)
PER_HALAMAN = 25


def _tahun():
    t = request.args.get("tahun", str(date.today().year))
    if not (t.isdigit() and 2000 <= int(t) <= 2100):
        abort(400)
    return int(t)


# Setiap laporan: (judul, kolom, SQL). Parameter selalu (awal_tahun, awal_tahun_berikutnya).
LAPORAN = {
    "pendapatan_bulanan": (
        "Pendapatan per bulan (tagihan lunas)",
        ["Bulan", "Jumlah transaksi", "Pendapatan"],
        "SELECT MONTH(tanggal_pembayaran) AS bulan, COUNT(*) AS transaksi, SUM(total_tagihan) AS pendapatan "
        "FROM pembayaran WHERE status_pembayaran = 'lunas' AND tanggal_pembayaran >= %s AND tanggal_pembayaran < %s "
        "GROUP BY MONTH(tanggal_pembayaran) ORDER BY bulan"),
    "diagnosa_teratas": (
        "10 diagnosa terbanyak",
        ["Kode", "Diagnosa", "Jumlah kunjungan"],
        "SELECT g.kode_diagnosa, g.nama_diagnosa, COUNT(*) AS jumlah FROM rekam_medis r "
        "JOIN diagnosa g ON g.id_diagnosa = r.id_diagnosa "
        "WHERE r.tanggal_kunjungan >= %s AND r.tanggal_kunjungan < %s "
        "GROUP BY g.id_diagnosa, g.kode_diagnosa, g.nama_diagnosa ORDER BY jumlah DESC LIMIT 10"),
    "dokter_teratas": (
        "10 dokter dengan kunjungan terbanyak",
        ["Dokter", "Spesialisasi", "Jumlah kunjungan"],
        "SELECT d.nama_dokter, s.nama_spesialisasi, COUNT(*) AS jumlah FROM rekam_medis r "
        "JOIN dokter d ON d.id_dokter = r.id_dokter JOIN spesialisasi s ON s.id_spesialisasi = d.id_spesialisasi "
        "WHERE r.tanggal_kunjungan >= %s AND r.tanggal_kunjungan < %s "
        "GROUP BY d.id_dokter, d.nama_dokter, s.nama_spesialisasi ORDER BY jumlah DESC LIMIT 10"),
    "obat_teratas": (
        "10 obat paling banyak diresepkan (jumlah unit)",
        ["Kode", "Obat", "Total unit"],
        "SELECT o.kode_obat, o.nama_obat, SUM(dr.jumlah_obat) AS jumlah FROM resep rs "
        "JOIN detail_resep dr ON dr.id_resep = rs.id_resep JOIN obat o ON o.id_obat = dr.id_obat "
        "WHERE rs.tanggal_resep >= %s AND rs.tanggal_resep < %s AND rs.status_resep <> 'dibatalkan' "
        "GROUP BY o.id_obat, o.kode_obat, o.nama_obat ORDER BY jumlah DESC LIMIT 10"),
}
NAMA_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


@bp.route("/laporan")
@peran_wajib("admin", "manajer")
def halaman():
    return render_template("laporan.html", daftar={k: v[0] for k, v in LAPORAN.items()}, tahun=date.today().year)


@bp.route("/laporan/data/<nama>")
@peran_wajib("admin", "manajer")
def data(nama):
    if nama not in LAPORAN:
        abort(404)
    tahun = _tahun()
    judul, kolom, sql = LAPORAN[nama]
    baris, ms = ukur(semua, sql, (date(tahun, 1, 1), date(tahun + 1, 1, 1)))
    hasil = []
    for b in baris:
        v = list(b.values())
        if nama == "pendapatan_bulanan":
            v[0] = NAMA_BULAN[v[0] - 1]
        hasil.append([float(x) if hasattr(x, "as_tuple") else x for x in v])
    return jsonify(judul=judul, kolom=kolom, baris=hasil, ms=ms, tahun=tahun)


@bp.route("/audit")
@peran_wajib("admin", "manajer")
def audit():
    tabel = request.args.get("tabel", "")
    aksi = request.args.get("aksi", "")
    h = request.args.get("hal", "1")
    hal = max(1, min(int(h), 500)) if h.isdigit() else 1
    where, par = [], []
    if tabel in ("pasien", "obat", "pembayaran", "pengguna"):
        where.append("a.nama_tabel = %s")
        par.append(tabel)
    if aksi in ("INSERT", "UPDATE", "DELETE", "LOGIN", "LOGIN_GAGAL"):
        where.append("a.jenis_aksi = %s")
        par.append(aksi)
    baris, ms = ukur(semua,
                     "SELECT a.id_catatan, a.waktu_kejadian, u.nama_pengguna, a.nama_tabel, a.jenis_aksi, a.id_data_diubah, "
                     "a.data_lama, a.data_baru, a.alamat_ip FROM catatan_audit a "
                     "LEFT JOIN pengguna u ON u.id_pengguna = a.id_pengguna"
                     + (" WHERE " + " AND ".join(where) if where else "")
                     + " ORDER BY a.id_catatan DESC LIMIT %s OFFSET %s", par + [PER_HALAMAN + 1, (hal - 1) * PER_HALAMAN])
    return render_template("audit.html", baris=baris[:PER_HALAMAN], ada_berikut=len(baris) > PER_HALAMAN,
                           tabel=tabel, aksi=aksi, hal=hal, ms=ms)
