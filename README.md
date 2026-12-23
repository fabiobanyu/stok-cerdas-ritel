# Stok Cerdas

<div align="justify">

Berapa stok yang perlu disiapkan toko untuk 7 hari ke depan, jika data penjualannya sendiri tidak lengkap? Saat barang habis, penjualan berhenti tercatat padahal pembeli masih ada. Proyek ini menaksir permintaan yang hilang, memprakirakan permintaan, lalu mengubahnya menjadi saran stok.

**[Coba demonya](https://fabiobanyu.github.io/stok-cerdas-ritel/)**

[![Tampilan demo](reports/figures/demo.jpg)](https://fabiobanyu.github.io/stok-cerdas-ritel/)

## Hasil

Model dan ukuran keberhasilan dikunci lebih dulu, lalu diuji pada 26 Juni-2 Juli 2024. Setelah itu model tidak diubah lagi.

- **Biaya stok:** rugi karena kehabisan ditambah rugi karena barang tersisa, dirata-ratakan pada lima tingkat aman (50% sampai 90%).
- **Hari nyata:** hari uji yang stoknya tidak pernah habis, sehingga permintaannya diketahui.
- **Stok habis buatan:** riwayat 12.000 deret toko-produk dibatasi dengan sengaja, untuk menguji model saat datanya banyak yang hilang.
- **Kuantil 28 hari:** stok diambil dari sebaran penjualan 28 hari terakhir, tanpa model.

| Biaya stok model utama dibandingkan dengan | Hari nyata dengan stok lengkap | Stok habis buatan |
|---|---|---|
| Kuantil 28 hari (aturan sederhana) | **15,3% lebih murah** | 28,2% lebih murah |
| Penjualan minggu lalu | 34,6% lebih murah | 46,1% lebih murah |
| Rata-rata 4 minggu | 35,7% lebih murah | 44,2% lebih murah |
| Model yang sama tanpa pemulihan permintaan | **7,7% lebih mahal** | 19,6% lebih murah |

Ukuran utama adalah baris pertama pada hari nyata, dengan selang 95% dari 14,4% sampai 16,3%. Penjualan minggu lalu dan rata-rata 4 minggu tidak menyesuaikan tingkat aman, jadi selisihnya tampak lebih besar.

**Hasil ini banyak bertumpu pada satu hari.** Sebesar 55,4% dari penghematan berasal dari Minggu 30 Juni, hari paling ramai dalam data. Tanpa hari itu, keunggulannya 8,5%.

![Hasil uji akhir](reports/figures/07_hasil_uji_akhir.png)

### Mengapa kalah dari model tanpa pemulihan?

Hari nyata hanya bisa dinilai saat stoknya lengkap, yaitu 59,0% hari uji. Hari seperti itu cenderung lebih sepi, sehingga model yang menyetok lebih sedikit diuntungkan.

Dampaknya diukur dengan simulasi pada masa validasi, karena di sana permintaan asli diketahui:

| Biaya dibandingkan dengan model tanpa pemulihan | Hanya hari stok lengkap | Semua hari |
|---|---|---|
| Model utama | 16,2% lebih mahal | 14,8% lebih murah |
| Model yang belajar dari permintaan asli | 22,8% lebih mahal | 16,4% lebih murah |

Bahkan model yang belajar dari permintaan asli tampak kalah jika hanya hari stok lengkap yang dinilai. Di toko nyata, permintaan saat stok habis tidak pernah tercatat, jadi pemenang untuk semua hari belum bisa dipastikan.

![Biaya pada simulasi](reports/figures/10_simulasi_biaya.png)

### Harga yang dibayar: sisa stok lebih banyak

Pada hari nyata dengan stok lengkap dan tingkat aman 75%:

| Cara | Permintaan terlayani | Sisa stok (% dari permintaan) |
|---|---|---|
| Model utama | 96,7% | 47,3% |
| Model tanpa pemulihan | 93,2% | 32,1% |
| Kuantil 28 hari | 86,5% | 27,0% |

### Seberapa kuat hasil ini?

![Penghematan per hari](reports/figures/11_hemat_per_hari.png)

- **Per hari:** pada gladi bersih (percobaan prosedur uji akhir pada 12-18 Juni), model utama lebih murah setiap hari (7,9% sampai 24,4%). Pada uji akhir, hasilnya berkisar dari 0,6% lebih mahal sampai 43,2% lebih murah.
- **Terhadap kuantil 28 hari:** lebih murah 18,2% saat validasi, 16,9% saat gladi bersih, dan 15,3% saat uji akhir.
- **Terhadap model tanpa pemulihan:** berubah antarminggu, dari 1,7% lebih murah saat validasi, 3,4% lebih mahal saat gladi bersih, sampai 7,7% lebih mahal saat uji akhir. Kekalahan di gladi bersih sudah diketahui sebelum data uji dibuka. Selang 95% hanya menghitung perbedaan antartoko, bukan antarminggu.
- **Terhadap aturan sederhana yang lebih baik:** kuantil 28 hari adalah yang terkuat dari tiga aturan yang dipilih sebelum uji. Jika aturan itu juga memakai permintaan pulihan dan pola mingguan, keunggulan model utama menyusut menjadi 8,1%. Pembanding ini dihitung setelah uji akhir.

## Demo

Buka [demo online](https://fabiobanyu.github.io/stok-cerdas-ritel/). Tanpa internet, unduh repo ini lalu buka `demo/index.html` di peramban. Demo dibuka dengan model utama karena model itu yang dikunci sebelum uji, bukan karena selalu paling murah.

- Pilih satu dari 200 deret toko-produk, yang diambil acak menurut volume penjualan.
- Geser rugi kehabisan dan rugi terbuang. Saran stok dihitung ulang saat itu juga.
- Bandingkan saran model utama, model tanpa pemulihan, dan aturan sederhana dengan penjualan yang terjadi.

## Cara kerja

1. **Memulihkan permintaan.** LightGBM menaksir penjualan yang hilang saat stok habis. Pada masa validasi, galatnya (WAPE) turun dari 42,0% menjadi 17,8%. Rumus sederhana tanpa LightGBM sudah mencapai 18,5%, jadi tambahan dari LightGBM kecil. Caranya diuji dengan menyembunyikan sebagian jam pada hari yang stoknya lengkap.
2. **Memprakirakan 7 hari.** LightGBM memberi lima tingkat permintaan, dari kuantil 50% sampai 90%.
3. **Memilih stok.** Tingkat aman = rugi kehabisan / (rugi kehabisan + rugi terbuang). Jika kehabisan merugikan Rp3.000 dan barang terbuang Rp1.000 per unit, stok ditujukan agar cukup pada 75% hari.

Data dibagi menurut waktu: latih sampai 11 Juni, validasi 12-25 Juni, uji 26 Juni-2 Juli. Sebelum uji, model dilatih ulang sampai 25 Juni. Selang 95% dihitung dengan bootstrap per toko.

Penjelasan lengkap ada di [stok_cerdas.ipynb](stok_cerdas.ipynb).

## Data

[FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) dari Dingdong-Inc, lisensi CC BY 4.0. Data latihnya berisi 4,5 juta baris: 50.000 deret toko-produk dari 898 toko dan 865 produk selama 90 hari. Stok sempat habis pada 44,3% hari.

Makalah: Wang dkk., [arXiv:2505.16319](https://arxiv.org/abs/2505.16319).

## Batasan

- Data berasal dari Tiongkok dan masa ujinya hanya satu minggu.
- Penjualan memakai unit indeks karena angka aslinya disamarkan. Tidak ada data harga, jadi nilai rupiah hanya skenario.
- Permintaan dihitung pada pukul 06.00-22.00. Penjualan di luar jam itu, 4,8% dari total, tidak dihitung.
- Sisa barang dianggap terbuang pada akhir hari, dan stok diisi sekali setiap pagi.
- Diskon, promo, dan libur 7 hari ke depan dianggap sudah direncanakan toko.
- Uji "stok habis buatan" memakai 12.000 deret yang paling jarang habis dan dinilai pada 67,4% hari uji yang stoknya lengkap. Pembatasan stoknya sejenis dengan salah satu latihan model pemulihan. Tanpa latihan itu, hasil simulasi hampir sama: 14,5% lebih murah, bukan 14,8%.
- Pada masa validasi, satu rata-rata umum di langkah pemulihan ikut membaca 14 hari validasi. Tanpa itu, WAPE LightGBM 17,81%, bukan 17,78%. Uji akhir tidak terpengaruh.
- Data uji dibaca lagi setelah uji akhir untuk mengisi demo dan membuat telaah. Hasilnya tidak dipakai mengubah model.
- Produk 267 dan 589 dikeluarkan karena catatan diskonnya janggal.

## Menjalankan ulang

Dibuat dengan Python 3.14 di Windows. Versi pustaka dikunci di `requirements.txt`.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m ipykernel install --sys-prefix --name stok-cerdas --display-name "Stok Cerdas"
```

Unduh data dari Hugging Face, lalu simpan sebagai `data/raw/train.parquet` dan `data/raw/eval.parquet`:

```powershell
$asal = "https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/refs%2Fconvert%2Fparquet/default"
New-Item -ItemType Directory -Force data\raw
Invoke-WebRequest "$asal/train/0000.parquet" -OutFile data\raw\train.parquet
Invoke-WebRequest "$asal/eval/0000.parquet" -OutFile data\raw\eval.parquet
```

Jalankan analisis secara berurutan. Baris `uji_akhir latihan` adalah gladi bersih:

```powershell
.venv\Scripts\python -m src.periksa_data
.venv\Scripts\python -m src.uji_pemulihan
.venv\Scripts\python -m src.uji_prakiraan nyata
.venv\Scripts\python -m src.uji_prakiraan buatan
.venv\Scripts\python -m src.grafik_prakiraan
.venv\Scripts\python -m src.uji_akhir latihan nyata
.venv\Scripts\python -m src.uji_akhir akhir nyata
.venv\Scripts\python -m src.uji_akhir akhir buatan
.venv\Scripts\python -m src.siapkan_demo rekam nyata
.venv\Scripts\python -m src.siapkan_demo rekam buatan
.venv\Scripts\python -m src.telaah_akhir
.venv\Scripts\python -m src.telaah_lanjutan simulasi lengkap
.venv\Scripts\python -m src.telaah_lanjutan simulasi pola
.venv\Scripts\python -m src.telaah_lanjutan tulis
.venv\Scripts\python -m src.grafik_akhir
.venv\Scripts\python -m src.siapkan_demo tulis
.venv\Scripts\python -m pytest
```

| Folder | Isi |
|---|---|
| `src/` | kode data, pemulihan, prakiraan, keputusan stok, dan uji |
| `tests/` | tes rumus, kebocoran waktu, dan kecocokan angka demo serta README |
| `reports/` | grafik PNG dan tabel CSV |
| `demo/` | halaman web statis |
| `docs/kunci_model.json` | catatan model yang dikunci sebelum uji akhir |

## Lisensi

Kode berlisensi [MIT](LICENSE), hak cipta Fabio Banyu Cyto. Data tetap mengikuti lisensi aslinya, CC BY 4.0.

</div>
