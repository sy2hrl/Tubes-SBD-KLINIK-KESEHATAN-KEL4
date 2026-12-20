"""CRUD tabel obat. Perubahan harga/stok tercatat otomatis oleh trigger audit di database."""
import re
from decimal import Decimal, InvalidOperation

import pymysql
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from basisdata import awalan_like, satu, semua, transaksi, ukur
from keamanan import catat, peran_wajib

bp = Blueprint("obat", __name__, url_prefix="/obat")
PER_HALAMAN = 20


def _halaman():
    h = request.args.get("hal", "1")
    return max(1, min(int(h), 500)) if h.isdigit() else 1


def _validasi(form, baru):
    d, galat = {}, []
    d["kode"] = form.get("kode_obat", "").strip().upper()
    if baru and not re.fullmatch(r"[A-Z0-9-]{3,15}", d["kode"]):
        galat.append("Kode obat 3-15 karakter (huruf besar, angka, tanda minus).")
    d["nama"] = form.get("nama_obat", "").strip()
    if not 3 <= len(d["nama"]) <= 120:
        galat.append("Nama obat 3-120 karakter.")
    d["kategori"] = form.get("kategori_obat", "").strip()
    if not 2 <= len(d["kategori"]) <= 60:
        galat.append("Kategori 2-60 karakter.")
    d["satuan"] = form.get("satuan_obat", "").strip()
    if not 2 <= len(d["satuan"]) <= 20:
        galat.append("Satuan 2-20 karakter.")
    try:
        d["harga"] = Decimal(form.get("harga_obat", "").strip())
        if not Decimal(0) <= d["harga"] <= Decimal("100000000"):
            raise InvalidOperation
    except InvalidOperation:
        galat.append("Harga harus angka 0 sampai 100.000.000.")
    s = form.get("stok_obat", "").strip()
    if re.fullmatch(r"\d{1,7}", s):
        d["stok"] = int(s)
    else:
        galat.append("Stok harus bilangan bulat 0 atau lebih.")
    return d, galat


@bp.route("/")
@peran_wajib("admin", "dokter")
def daftar():
    q = request.args.get("q", "").strip()[:60]
    hal = _halaman()
    if q:
        sql, par = "WHERE nama_obat LIKE %s OR kode_obat LIKE %s", [awalan_like(q), awalan_like(q.upper())]
    else:
        sql, par = "", []
    baris, ms = ukur(semua, "SELECT id_obat, kode_obat, nama_obat, kategori_obat, satuan_obat, harga_obat, stok_obat "
                            "FROM obat " + sql + " ORDER BY id_obat LIMIT %s OFFSET %s",
                     par + [PER_HALAMAN + 1, (hal - 1) * PER_HALAMAN])
    return render_template("obat_daftar.html", baris=baris[:PER_HALAMAN], ada_berikut=len(baris) > PER_HALAMAN,
                           q=q, hal=hal, ms=ms)


@bp.route("/baru", methods=["GET", "POST"])
@peran_wajib("admin")
def baru():
    if request.method == "POST":
        d, galat = _validasi(request.form, baru=True)
        if not galat:
            try:
                with transaksi() as c:
                    c.execute("INSERT INTO obat (kode_obat, nama_obat, kategori_obat, satuan_obat, harga_obat, stok_obat) "
                              "VALUES (%s, %s, %s, %s, %s, %s)",
                              (d["kode"], d["nama"], d["kategori"], d["satuan"], d["harga"], d["stok"]))
                    catat("obat", "INSERT", c.lastrowid, None,
                          "kode=%s;harga=%s;stok=%s" % (d["kode"], d["harga"], d["stok"]), kursor=c)
                flash("Obat %s ditambahkan." % d["nama"], "ok")
                return redirect(url_for("obat.daftar", q=d["kode"]))
            except pymysql.err.IntegrityError as e:
                if e.args[0] == 1062:
                    galat.append("Kode obat sudah dipakai.")
                elif e.args[0] == 3819 or e.args[0] == 4025:
                    galat.append("Harga atau stok melanggar batas yang diizinkan.")
                else:
                    raise
        for g in galat:
            flash(g, "galat")
    return render_template("obat_form.html", judul="Obat Baru", o=request.form, baru=True)


@bp.route("/<int:id_obat>/ubah", methods=["GET", "POST"])
@peran_wajib("admin")
def ubah(id_obat):
    o = satu("SELECT * FROM obat WHERE id_obat = %s", (id_obat,))
    if o is None:
        abort(404)
    if request.method == "POST":
        d, galat = _validasi(request.form, baru=False)
        if not galat:
            # UPDATE di sini memicu trigger trg_audit_obat_upd (harga/stok) di database
            with transaksi() as c:
                c.execute("UPDATE obat SET nama_obat=%s, kategori_obat=%s, satuan_obat=%s, harga_obat=%s, stok_obat=%s "
                          "WHERE id_obat=%s", (d["nama"], d["kategori"], d["satuan"], d["harga"], d["stok"], id_obat))
            flash("Obat diperbarui.", "ok")
            return redirect(url_for("obat.daftar", q=o["kode_obat"]))
        for g in galat:
            flash(g, "galat")
        isi = request.form
    else:
        isi = o
    return render_template("obat_form.html", judul="Ubah Obat", o=isi, baru=False, id_obat=id_obat, kode=o["kode_obat"])


@bp.route("/<int:id_obat>/hapus", methods=["POST"])
@peran_wajib("admin")
def hapus(id_obat):
    o = satu("SELECT kode_obat, nama_obat FROM obat WHERE id_obat = %s", (id_obat,))
    if o is None:
        abort(404)
    try:
        with transaksi() as c:
            c.execute("DELETE FROM obat WHERE id_obat = %s", (id_obat,))
            catat("obat", "DELETE", id_obat, "kode=%s;nama=%s" % (o["kode_obat"], o["nama_obat"]), None, kursor=c)
    except pymysql.err.IntegrityError as e:
        if e.args[0] in (1451, 1217):   # 1451 MariaDB; MySQL 8 memberi 1217 bila akun tak punya hak table-level
            flash("Obat tidak bisa dihapus karena sudah pernah diresepkan (dilindungi foreign key).", "galat")
            return redirect(url_for("obat.daftar", q=o["kode_obat"]))
        raise
    flash("Obat %s dihapus." % o["nama_obat"], "ok")
    return redirect(url_for("obat.daftar"))
