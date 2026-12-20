"""Autentikasi (bcrypt), kontrol akses per peran, perlindungan CSRF, dan pencatatan audit."""
import functools
import os
import secrets

import bcrypt
from flask import abort, redirect, request, session, url_for

from basisdata import eksekusi, satu

BIAYA_BCRYPT = int(os.environ.get("BCRYPT_COST", "12"))
MAKS_GAGAL = 5          # percobaan login gagal berturut-turut
JENDELA_MENIT = 15      # lama akun terkunci sementara
_hash_palsu = None


# ---------- kata sandi ----------
def _potong(sandi):
    """bcrypt hanya membaca 72 byte pertama."""
    return sandi.encode("utf-8")[:72]


def buat_hash(sandi):
    return bcrypt.hashpw(_potong(sandi), bcrypt.gensalt(rounds=BIAYA_BCRYPT)).decode("ascii")


def cocok(sandi, hash_tersimpan):
    try:
        return bcrypt.checkpw(_potong(sandi), hash_tersimpan.encode("ascii"))
    except ValueError:
        return False


def _ambil_hash_palsu():
    global _hash_palsu
    if _hash_palsu is None:
        _hash_palsu = buat_hash("kata-sandi-palsu")
    return _hash_palsu


# ---------- audit ----------
def catat(tabel, aksi, id_data=None, lama=None, baru=None, id_pengguna="sesi", kursor=None):
    """Tulis satu baris ke catatan_audit. Di dalam transaksi, berikan kursor agar ikut di-commit/rollback."""
    if id_pengguna == "sesi":
        id_pengguna = session.get("id_pengguna")
    sql = ("INSERT INTO catatan_audit (id_pengguna, nama_tabel, jenis_aksi, id_data_diubah, data_lama, data_baru, alamat_ip) "
           "VALUES (%s, %s, %s, %s, %s, %s, %s)")
    par = (id_pengguna, tabel, aksi, id_data, lama, baru, request.remote_addr)
    if kursor is not None:
        kursor.execute(sql, par)
    else:
        eksekusi(sql, par)


# ---------- login ----------
def coba_login(nama, sandi):
    """Mengembalikan (hasil, pengguna). hasil: 'ok', 'gagal', atau 'terkunci'."""
    pengguna = satu("SELECT id_pengguna, id_dokter, nama_pengguna, kata_sandi_hash, peran_pengguna, status_aktif "
                    "FROM pengguna WHERE nama_pengguna = %s", (nama,))
    if pengguna is None:
        cocok(sandi, _ambil_hash_palsu())   # waktu respons sama, agar nama pengguna tidak bisa ditebak
        catat("pengguna", "LOGIN_GAGAL", None, None, "nama=" + nama[:50], id_pengguna=None)
        return "gagal", None

    gagal = satu(
        "SELECT COUNT(*) AS n FROM catatan_audit "
        "WHERE id_pengguna = %s AND jenis_aksi = 'LOGIN_GAGAL' AND data_baru NOT LIKE 'terkunci%%' "
        "AND waktu_kejadian > NOW() - INTERVAL %s MINUTE "
        "AND waktu_kejadian > COALESCE((SELECT MAX(waktu_kejadian) FROM catatan_audit "
        "                                WHERE id_pengguna = %s AND jenis_aksi = 'LOGIN'), '1970-01-01')",
        (pengguna["id_pengguna"], JENDELA_MENIT, pengguna["id_pengguna"]))
    if gagal["n"] >= MAKS_GAGAL:
        catat("pengguna", "LOGIN_GAGAL", pengguna["id_pengguna"], None, "terkunci sementara",
              id_pengguna=pengguna["id_pengguna"])
        return "terkunci", None

    if pengguna["status_aktif"] != "aktif" or not cocok(sandi, pengguna["kata_sandi_hash"]):
        catat("pengguna", "LOGIN_GAGAL", pengguna["id_pengguna"], None, "kata sandi salah atau akun nonaktif",
              id_pengguna=pengguna["id_pengguna"])
        return "gagal", None

    catat("pengguna", "LOGIN", pengguna["id_pengguna"], None, None, id_pengguna=pengguna["id_pengguna"])
    return "ok", pengguna


def alamat_aman(tujuan):
    """Cegah open redirect: hanya alamat relatif di situs ini."""
    return bool(tujuan) and tujuan.startswith("/") and not tujuan.startswith("//") and "\\" not in tujuan


# ---------- hak akses ----------
def login_wajib(fungsi):
    @functools.wraps(fungsi)
    def bungkus(*a, **k):
        if "id_pengguna" not in session:
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return fungsi(*a, **k)
    return bungkus


def peran_wajib(*peran):
    def hiasan(fungsi):
        @functools.wraps(fungsi)
        def bungkus(*a, **k):
            if "id_pengguna" not in session:
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            if session.get("peran") not in peran:
                abort(403)
            return fungsi(*a, **k)
        return bungkus
    return hiasan


# ---------- CSRF ----------
def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def periksa_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        kirim = request.form.get("_csrf") or request.headers.get("X-CSRF-Token") or ""
        asli = session.get("csrf") or ""
        if not asli or not kirim or not secrets.compare_digest(kirim, asli):   # token kosong tidak boleh dianggap cocok
            abort(400)
