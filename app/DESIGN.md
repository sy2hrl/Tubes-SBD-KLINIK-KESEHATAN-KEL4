---
name: klinik-kesehatan
description: Gaya situs rumah sakit Indonesia: putih bersih, judul Poppins huruf kapital, teks Inter abu-abu, aksen teal, kartu putih berbayang tipis, band teal lebar penuh, footer abu gelap. Dipakai untuk semua halaman aplikasi Klinik Kesehatan.

colors:
  text: "#555555"          # teks utama
  heading: "#222222"
  muted: "#969696"
  canvas: "#ffffff"        # halaman publik
  surface: "#f5f6f8"       # latar halaman petugas
  hairline: "#e3e6ea"
  teal-band: "#00a3c8"     # band lebar penuh (teks putih besar)
  teal-pill: "#17a2b8"     # tombol pil header, menu aktif, lingkaran angka
  teal-dark: "#127f91"     # tombol/teks kecil di atas putih (kontras cukup)
  link-blue: "#007bff"     # tautan dan judul kartu
  footer: "#555555"
  danger: "#c0392b"

typography:
  heading: Poppins 500/600 (berkas lokal static/fonts, OFL)
  body: Inter 400, 14px, line-height 1.6
  section-title: Poppins 600, 22px, UPPERCASE, rata tengah, warna text
  band-title: Poppins 600, 30px, UPPERCASE, putih
  table-head: Poppins 600, 12.5px, UPPERCASE

radius: { pill: 25px, card: 6px, input: 6px, tag: 3px }
shadow: { card: "0 2px 14px rgba(0,0,0,.08)" }
container: 1110px (publik), 1180px (halaman petugas)
---

# Aturan

## Beranda publik (`templates/beranda.html`, rute `/beranda`)
Urutan bagian, jangan diubah tanpa alasan:
1. **Header dua baris**: baris atas logo + nama (Poppins uppercase) dan info kontak teal; garis tipis; baris bawah menu teks + satu-satunya tombol pil teal "Login" (menuju `/login`).
2. **Hero** foto lebar penuh dengan lapisan gelap dan judul putih (tanpa formulir).
3. **Judul section** uppercase di tengah; tiga kartu bergambar (judul biru, teks abu).
4. **Band teal bergambar** (foto + lapisan teal 86%): judul besar uppercase + satu kalimat, tanpa daftar.
5. **Layanan spesialis**: kartu putih dengan lingkaran teal berisi angka (semua baris tabel `spesialisasi` + jumlah `dokter` aktif).
6. **Footer** abu gelap tiga kolom, baris hak cipta.

Halaman depan sengaja sederhana: tidak ada kotak pencarian, tidak ada form login, dan hanya satu tombol Login.

## Halaman login (`templates/login.html`, rute `/login`)
Header publik (tanpa tombol Login), latar foto + lapisan teal 88%, satu kartu putih di tengah berisi judul, pesan,
form nama pengguna + kata sandi, tombol pil "Login", dan tautan kembali ke beranda.

## Halaman petugas
- Header putih satu baris, menu berbentuk pil; menu aktif = pil teal berteks putih.
- Latar `surface`, konten di kartu putih berbayang; tabel berbayang dengan kepala kolom uppercase.
- Tombol utama pil `teal-dark`; tombol kedua pil putih bergaris; status pakai `.lencana` (hijau/kuning/merah muda).

## Batasan
- Jangan memakai nama, logo, foto, atau teks rumah sakit mana pun; nama aplikasi tetap "Klinik Kesehatan" dan semua data fiktif.
- CSP aplikasi `default-src 'self'`: tanpa `style=`/`<script>` inline, tanpa font/gambar dari luar. Semua aset di `static/`.
- Struktur tabel dan teks yang diperiksa `uji_app.py` (mis. "Ukuran data", `<tr>` polos, "Tidak ada ... yang cocok") jangan diubah.
- Konten mengikuti ERD: spesialisasi, dokter, pasien, rekam medis, resep, obat, pembayaran (tunai/transfer/kartu/asuransi).
