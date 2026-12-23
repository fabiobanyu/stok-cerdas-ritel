# Rancangan: Stok Cerdas

<div align="justify">

Ditulis sebelum analisis dimulai (23 Des 2026). Perubahan setelahnya dicatat di bagian 11.

## 1. Tujuan
Mengubah prakiraan permintaan menjadi keputusan stok, lalu menguji keputusan itu dengan jujur.

**Pertanyaan bisnis:** untuk 7 hari ke depan, berapa stok harian tiap produk di tiap toko supaya kerugian akibat barang terbuang dan kehabisan stok sekecil mungkin?

**Inti cerita:** saat barang habis, penjualan tercatat berhenti padahal pembeli masih ada. Jika model belajar dari angka itu, toko akan terus menyetok terlalu sedikit.

## 2. Hasil akhir
1. **Demo web** yang bisa dibuka tanpa instalasi.
2. **Repo** berisi kode, tes, satu notebook ringkas, dan README yang dimulai dari hasil.
3. **Grafik PNG dan tabel CSV**.

Sketsa demo:

```
STOK CERDAS        Toko [ 12 v ]   Produk [ 38 v ]

Rugi per unit jika kehabisan  [------o--]  Rp3.000
Rugi per unit jika terbuang   [--o------]  Rp1.000

Saran stok hari ke-1: 8,4 unit indeks   (aturan sederhana: 6,0)

[grafik: penjualan tercatat, permintaan pulihan,
         prakiraan 7 hari beserta rentangnya]

Hasil uji 7 hari: biaya Stok Cerdas vs aturan sederhana
```

Angka di sketsa hanya contoh tampilan, bukan hasil.

## 3. Data
FreshRetailNet-50K, Dingdong-Inc, lisensi CC BY 4.0 (wajib mencantumkan sumber).

| Hal | Isi | Status |
|---|---|---|
| Ukuran | 4,5 juta baris latih + 350 ribu baris uji, parquet 114,8 MB | dicek di Hugging Face |
| Cakupan | 50.000 deret toko-produk, 898 toko, 865 produk, 18 kota di Tiongkok | dari kartu data |
| Waktu latih | 28 Mar-25 Jun 2024 (90 hari) | dicek dari rentang kolom tanggal |
| Waktu uji | mulai 26 Jun 2024, 7 hari per deret | dicek pada baris contoh, dipastikan lagi setelah unduh |
| Stok habis | nilai `1` pada `hours_stock_status` berarti habis | disimpulkan dari baris contoh, diuji lagi pada seluruh data |

**Batas data yang harus ditulis terbuka:**
- Toko dan produk hanya berupa kode. Demo tidak boleh mengarang nama seperti "bayam" atau "susu".
- Penjualan sudah dikalikan koefisien rahasia. Satuannya ditulis "unit indeks", bukan kg atau buah.
- Tidak ada harga, biaya, maupun jumlah pesanan toko, jadi pembandingnya aturan sederhana, bukan kebiasaan toko yang sebenarnya. Nilai rupiah adalah skenario yang digeser pengguna. Hasil utama dilaporkan sebagai persen selisih biaya terhadap aturan sederhana.
- Data dari Tiongkok dan hanya 97 hari, jadi tidak mewakili Indonesia atau musim setahun penuh.

## 4. Cara kerja

### Langkah A: pulihkan permintaan yang hilang
Tiga cara dibandingkan:
1. Tanpa pemulihan (penjualan tercatat apa adanya).
2. Profil jam. Contoh: sebuah produk biasanya menjual 60% dari total harian sebelum pukul 16.00. Stok habis pukul 16.00 dan tercatat 6 unit, maka taksiran permintaannya 6 / 0,60 = 10 unit.
3. Model LightGBM yang menaksir total penjualan pada jam yang hilang (semula direncanakan per jam).

### Langkah B: prakiraan 7 hari
LightGBM kuantil, yaitu model yang memberi rentang kemungkinan permintaan, bukan hanya satu angka. Fitur: penjualan masa lalu, hari dalam minggu, libur, diskon, aktivitas promo, kategori, toko.

Diskon, promo, dan libur dianggap sudah direncanakan toko. Cuaca aktual pada hari uji **tidak** dipakai karena belum diketahui saat memesan.

### Langkah C: ubah menjadi jumlah stok
Tingkat aman: `q = Cu / (Cu + Co)`

- `Cu`: rugi per unit saat kehabisan stok.
- `Co`: rugi per unit saat barang terbuang.
- Contoh: Cu Rp3.000 dan Co Rp1.000 menghasilkan q = 3.000 / 4.000 = 0,75. Artinya, stok dipilih agar cukup pada sekitar 75% kemungkinan permintaan.

Penyederhanaan: sisa barang dianggap terbuang pada akhir hari, dan stok diisi sekali setiap pagi.

## 5. Cara menguji
**Pembagian waktu:** latih s.d. 11 Jun, validasi 12-25 Jun, uji akhir 7 hari mulai 26 Jun. Setelah pilihan model dikunci, model dilatih ulang s.d. 25 Jun dan data uji dibuka sekali.

**Pembanding:**
- penjualan pada hari yang sama minggu lalu;
- rata-rata hari yang sama selama 4 minggu;
- kuantil penjualan 28 hari terakhir pada tingkat aman yang sama (diperkirakan pembanding terkuat);
- model yang sama tanpa pemulihan permintaan, untuk mengukur manfaat Langkah A.

**Masalah penting:** pada hari stok habis, permintaan sebenarnya tidak diketahui. Karena itu ada dua uji:
1. **Uji nyata:** hanya hari uji tanpa stok habis pukul 06.00-22.00. Kelemahannya, hari seperti ini cenderung hari yang permintaannya lebih rendah.
2. **Uji sensor buatan:** ambil deret yang hampir selalu tersedia, sembunyikan sebagian jam pada riwayatnya meniru pola nyata, lalu cek apakah pemulihan mendekati nilai asli dan memperbaiki keputusan stok.

**Ukuran:** WAPE (galat relatif), WPE (kecenderungan terlalu tinggi atau rendah), cakupan kuantil, dan biaya stok pada q = 0,5; 0,6; 0,7; 0,8; 0,9. Ketidakpastian selisih biaya dihitung dengan bootstrap per toko.

**Aturan kejujuran:** jika model kalah dari pembanding, hasil itu tetap dilaporkan dan demo memakai cara yang menang. Hasil tidak diklaim mengalahkan makalah asli kecuali cara ujinya sama.

## 6. Pilihan pendekatan
| Pilihan | Kelebihan | Kekurangan | Keputusan |
|---|---|---|---|
| **Web statis, hasil model dihitung lebih dulu** | cepat dibuka, tidak tidur, mudah masuk Vercel | hanya memuat contoh deret | **usulan** |
| Streamlit dengan model aktif | cepat dibuat, bisa memuat lebih banyak deret | server gratis bisa tidur saat dibuka | cadangan |
| Notebook saja | paling sederhana | kurang ramah bagi pembaca nonteknis | tidak dipilih |

Keputusan teknis lain:
- LightGBM, bukan deep learning: cepat dilatih pada CPU dan cocok untuk data tabel.
- Eksplorasi memakai seluruh data. Pelatihan dimulai dari sampel toko acak, lalu diperbesar jika memori 16 GB cukup.
- Demo memuat sekitar 200 deret yang diambil acak berlapis menurut volume penjualan, bukan dipilih yang hasilnya bagus.
- Demo memakai HTML, CSS, dan JavaScript biasa tanpa proses build.

## 7. Susunan folder
```
stok-cerdas-ritel/
  README.md  RANCANGAN.md  requirements.txt
  stok_cerdas.ipynb     cerita analisis, ringkas
  src/                  data, pemulihan, prakiraan, keputusan, evaluasi
  tests/                rumus stok, pemulihan, kebocoran waktu
  data/                 tidak masuk Git
  reports/              PNG dan CSV
  demo/                 web statis dan data JS
```

## 8. Tahapan
| Tahap | Keluaran | Selesai jika |
|---|---|---|
| 1. Data | unduhan, pemeriksaan, grafik pola stok habis | arti kolom dan jumlah baris terbukti |
| 2. Pemulihan | perbandingan 3 cara | diuji dengan sensor buatan |
| 3. Prakiraan dan stok | tabel biaya vs pembanding | uji akhir dijalankan sekali |
| 4. Demo | web interaktif | lancar di desktop dan ponsel |
| 5. Publikasi | README dan grafik siap posting | semua angka cocok dengan CSV |

Setelah tahap 2 ada titik henti: jika pemulihan tidak memberi manfaat, cerita proyek disesuaikan dengan temuan itu sebelum lanjut.

## 9. Di luar cakupan
Database atau SQL, data real-time, login, deep learning, dan klaim penghematan rupiah nyata.

## 10. Sumber
- Data: https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K
- Makalah: Wang dkk., "FreshRetailNet-50K", arXiv:2505.16319
- Kode pembanding asli: https://github.com/Dingdong-Inc/frn-50k-baseline

## 11. Perubahan dari rancangan
- **Demo tidak dibuka dengan cara yang menang.** Bagian 5 menyatakan demo memakai cara yang menang. Pada hari nyata dengan stok lengkap, model tanpa pemulihan lebih murah. Demo tetap dibuka dengan model utama karena model itu yang dikunci sebelum uji, dan simulasi menunjukkan penilaian hari stok lengkap bisa membalik pemenang. Kekalahannya ditulis di halaman yang sama dan ketiga cara bisa dipilih.
- **Telaah tambahan setelah uji akhir** (`src/telaah_akhir.py` dan `src/telaah_lanjutan.py`) hanya menjelaskan hasil. Model tidak diubah.

</div>
