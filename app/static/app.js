/* JavaScript sisi klien: konfirmasi, isian otomatis, baris obat dinamis, dan pemuatan laporan. */
(function () {
  "use strict";

  function csrf() {
    var el = document.querySelector('input[name="_csrf"]');
    return el ? el.value : "";
  }

  function tunda(fungsi, ms) {
    var t;
    return function () {
      var a = arguments, self = this;
      clearTimeout(t);
      t = setTimeout(function () { fungsi.apply(self, a); }, ms);
    };
  }

  function rupiah(n) {
    return "Rp " + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  function ambilJson(url) {
    return fetch(url, { headers: { "X-CSRF-Token": csrf() }, credentials: "same-origin" }).then(function (r) {
      if (!r.ok) { throw new Error("HTTP " + r.status); }
      return r.json();
    });
  }

  // 1. Konfirmasi sebelum kirim form (hapus, lunasi)
  document.querySelectorAll("form[data-konfirmasi]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (!window.confirm(f.getAttribute("data-konfirmasi"))) { e.preventDefault(); }
    });
  });

  // 2. Halaman pemeriksaan baru
  var formPeriksa = document.getElementById("form-pemeriksaan");
  if (formPeriksa) {
    var kartu = document.getElementById("nomor-kartu");
    var info = document.getElementById("info-pasien");
    var cekPasien = function () {
      var nilai = kartu.value.trim();
      if (nilai.length < 6) { info.textContent = ""; return; }
      ambilJson("/api/pasien?kartu=" + encodeURIComponent(nilai)).then(function (d) {
        info.textContent = d.ada ? "Pasien: " + d.nama + " (" + d.jk + ", lahir " + d.lahir + ")" : "Nomor kartu tidak ditemukan.";
      }).catch(function () { info.textContent = ""; });
    };
    kartu.addEventListener("input", tunda(cekPasien, 300));
    if (kartu.value) { cekPasien(); }

    var diag = document.getElementById("kode-diagnosa");
    var listDiag = document.getElementById("daftar-diagnosa");
    diag.addEventListener("input", tunda(function () {
      if (diag.value.length < 2) { return; }
      ambilJson("/api/diagnosa?q=" + encodeURIComponent(diag.value)).then(function (hasil) {
        listDiag.innerHTML = "";
        hasil.forEach(function (h) {
          var o = document.createElement("option");
          o.value = h.kode;
          o.label = h.nama;
          listDiag.appendChild(o);
        });
      });
    }, 250));

    var wadah = document.getElementById("baris-obat");
    var maks = parseInt(wadah.getAttribute("data-maks"), 10);
    var listObat = document.getElementById("daftar-obat");

    function tambahBaris() {
      if (wadah.children.length >= maks) { return; }
      var baris = document.createElement("div");
      baris.className = "baris-obat";
      baris.innerHTML =
        '<input name="kode_obat" list="daftar-obat" placeholder="Kode atau nama obat" autocomplete="off">' +
        '<input name="jumlah_obat" placeholder="Jumlah" inputmode="numeric" class="sempit">' +
        '<input name="aturan_pakai" placeholder="Aturan pakai (mis. 3 x 1 sehari)" maxlength="100">' +
        '<button type="button" class="tombol kecil bahaya hapus-baris" title="Hapus baris">&times;</button>';
      var kode = baris.querySelector('input[name="kode_obat"]');
      kode.addEventListener("input", tunda(function () {
        if (kode.value.length < 2) { return; }
        ambilJson("/api/obat?q=" + encodeURIComponent(kode.value)).then(function (hasil) {
          listObat.innerHTML = "";
          hasil.forEach(function (h) {
            var o = document.createElement("option");
            o.value = h.kode;
            o.label = h.nama + " | stok " + h.stok + " | " + rupiah(h.harga);
            listObat.appendChild(o);
          });
        });
      }, 250));
      baris.querySelector(".hapus-baris").addEventListener("click", function () { baris.remove(); });
      wadah.appendChild(baris);
    }
    document.getElementById("tambah-obat").addEventListener("click", tambahBaris);
    tambahBaris();
  }

  // 3. Halaman laporan: muat data JSON lalu gambar tabel dan batang (DOM API, bukan innerHTML)
  document.querySelectorAll(".muat-laporan").forEach(function (tombol) {
    tombol.addEventListener("click", function () {
      var bagian = tombol.closest(".laporan");
      var hasil = bagian.querySelector(".hasil");
      var tahun = document.getElementById("tahun").value;
      tombol.disabled = true;
      hasil.textContent = "Memuat... (mengagregasi jutaan baris)";
      ambilJson(bagian.getAttribute("data-url") + "?tahun=" + encodeURIComponent(tahun)).then(function (d) {
        var nilaiAkhir = d.baris.map(function (b) { return Number(b[b.length - 1]); });
        var maksNilai = Math.max.apply(null, nilaiAkhir.concat([0]));
        var tabel = document.createElement("table");
        var kepala = tabel.createTHead().insertRow();
        d.kolom.concat([""]).forEach(function (k, i) {
          var th = document.createElement("th");
          th.textContent = k;
          if (i === d.kolom.length - 1) { th.className = "angka"; }
          kepala.appendChild(th);
        });
        var badan = tabel.createTBody();
        d.baris.forEach(function (b, idx) {
          var tr = badan.insertRow();
          b.forEach(function (sel, i) {
            var td = tr.insertCell();
            var uang = i === b.length - 1 && d.kolom[i] === "Pendapatan";
            td.textContent = uang ? rupiah(sel) : (typeof sel === "number" ? sel.toLocaleString("id-ID") : sel);
            if (typeof sel === "number") { td.className = "angka"; }
          });
          var td = tr.insertCell();
          td.className = "batang-sel";
          var bar = document.createElement("span");
          bar.className = "batang";
          bar.style.width = (maksNilai ? Math.max(2, nilaiAkhir[idx] / maksNilai * 100) : 0) + "%";
          td.appendChild(bar);
        });
        hasil.textContent = "";
        hasil.appendChild(tabel);
        var cat = document.createElement("p");
        cat.className = "redup";
        cat.textContent = "Tahun " + d.tahun + " \u00b7 waktu query " + d.ms + " ms";
        hasil.appendChild(cat);
      }).catch(function (e) {
        hasil.textContent = "Gagal memuat laporan: " + e.message;
      }).then(function () { tombol.disabled = false; });
    });
  });

})();
