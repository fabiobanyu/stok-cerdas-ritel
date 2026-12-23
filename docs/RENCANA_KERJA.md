# Rencana Kerja: Stok Cerdas

<div align="justify">

**Tujuan:** mengubah prakiraan permintaan menjadi saran stok harian, lalu mengujinya terhadap aturan sederhana.
**Rancangan:** [RANCANGAN.md](../RANCANGAN.md).

## Batasan umum
- Jam jual: 06.00-22.00 (indeks jam 6 s.d. 21). `1` pada status stok berarti habis.
- Latih s.d. 2024-06-11, validasi 2024-06-12 s.d. 2024-06-25, uji 2024-06-26 s.d. 2024-07-02.
- Data uji tidak dipakai untuk memilih model. Dibuka sekali di tugas 4.
- Seed: 20261223. Cuaca aktual hari uji tidak menjadi fitur.
- Setiap angka di README berasal dari CSV di `reports/tables/`.

## Tugas 1: Data
Berkas: `src/data.py`, `src/periksa_data.py`, `tests/test_data.py`
- `muat(split) -> (DataFrame, jual[n,24], habis[n,24])`, urut toko, produk, tanggal.
- Tes: jumlah jam habis pada indeks 6-21 sama dengan `stock_hour6_22_cnt`; total per jam sama dengan `sale_amount`; tiap deret lengkap 90 dan 7 hari; tidak ada duplikat.
- Keluaran: tabel ringkasan, grafik pola stok habis per jam.

## Tugas 2: Pemulihan permintaan
Berkas: `src/pemulihan.py`, `src/uji_pemulihan.py`, `tests/test_pemulihan.py`
- `profil_jam(...)`, `pulihkan_profil(...)`, `pulihkan_lgbm(...)`; semua menghasilkan permintaan harian yang tidak pernah lebih kecil dari penjualan tercatat.
- Tes: 60% terjual lalu habis dengan 6 unit tercatat menghasilkan 10 unit; hari tanpa stok habis tidak berubah; hari yang habis sepanjang hari tidak menghasilkan nilai tak hingga.
- Uji sensor buatan: pola habis dari hari nyata ditempel ke hari lengkap pada masa validasi.
- **Titik henti:** periksa manfaat pemulihan sebelum tugas 3.

## Tugas 3: Prakiraan kuantil
Berkas: `src/prakiraan.py`, `tests/test_prakiraan.py`
- Fitur hanya dari tanggal sebelum titik awal prakiraan; satu model untuk horizon 1-7 dengan horizon sebagai fitur.
- Tes: mengubah data setelah titik awal tidak mengubah fitur; kuantil tidak saling silang.

## Tugas 4: Keputusan stok dan uji akhir
Berkas: `src/keputusan.py`, `src/uji_akhir.py`, `tests/test_keputusan.py`
- `tingkat_aman(cu, co)`, `biaya_stok(stok, permintaan, cu, co)`.
- Tes: (3000, 1000) menghasilkan 0,75; kurang 2 unit berbiaya 6000; lebih 2 unit berbiaya 2000.
- Pembanding sesuai rancangan bagian 5, bootstrap per toko, uji nyata dan uji sensor buatan.

## Tugas 5: Demo, notebook, README
Berkas: `demo/`, `stok_cerdas.ipynb`, `README.md`
- Sekitar 200 deret acak berlapis; saran stok dihitung di peramban dari kuantil.
- Periksa di desktop dan ponsel; cocokkan semua angka dengan CSV.

## Kondisi yang rawan salah
1. Stok habis sepanjang hari: penjualan nol, tidak ada petunjuk dari hari itu.
2. Penjualan tercatat pada jam yang ditandai habis: tidak boleh hilang.
3. Produk yang jarang laku: profil jam per produk terlalu berisik, perlu ditarik ke profil kategori.
4. Diskon besar mendadak: permintaan melonjak dari nol.
5. Penggeser biaya bernilai nol di demo: saran stok harus tetap masuk akal.

</div>
