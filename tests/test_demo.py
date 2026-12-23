"""Angka demo harus sama dengan tabel uji akhir."""
import json
from collections import Counter

import numpy as np
import pandas as pd
import pytest

from src.data import AKAR, TABEL
from src.keputusan import tingkat_aman
from src.siapkan_demo import METODE, halaman_berversi, pilih_deret
from src.telaah_lanjutan import ASLI, MENTAH


@pytest.fixture(scope="module")
def demo():
    teks = (AKAR / "demo" / "data.js").read_text(encoding="utf-8")
    return json.loads(teks.removeprefix("window.STOK = ").rstrip().rstrip(";"))


def test_penanda_versi_terbaru():
    teks = (AKAR / "demo" / "index.html").read_text(encoding="utf-8")
    assert teks.count("?v=") == 3
    assert teks == halaman_berversi()


def test_deret_berlapis_dan_lengkap(demo):
    assert Counter(s["lapis"] for s in demo["deret"]) == {k: 40 for k in range(5)}
    assert len({(s["toko"], s["produk"]) for s in demo["deret"]}) == 200
    for s in demo["deret"]:
        assert len(s["catat"]) == len(s["pulih"]) == 28 and len(s["uji"]) == len(s["habis"]) == 7
        assert all(p >= c - 0.011 for p, c in zip(s["pulih"], s["catat"]))
        for m in METODE:
            assert np.array(s[m]).shape == (7, 5) and (np.diff(s[m], axis=1) >= 0).all()


@pytest.mark.parametrize("dunia, nomor", [("nyata", 17), ("buatan", 21)])
def test_kurva_biaya_sama_dengan_tabel(demo, dunia, nomor):
    t = pd.read_csv(TABEL / f"{nomor}_akhir_{dunia}_stok.csv")
    for m, nama in METODE.items():
        for _, r in t[t["metode"] == nama].iterrows():
            k = demo["kurva"][dunia][m]
            q = tingkat_aman(r["rugi_kurang"], r["rugi_terbuang"])
            biaya = sum(r[c] * np.interp(q, demo["kisi"], k[n])
                        for c, n in (("rugi_kurang", "kurang"), ("rugi_terbuang", "lebih")))
            assert biaya == pytest.approx(r["biaya_per_unit"], abs=0.2)


def test_angka_telaah_demo_sama_dengan_tabel(demo):
    s = pd.read_csv(TABEL / "25_simulasi_biaya.csv").query("pemulihan_dilatih == 'lengkap' and acuan == @MENTAH")
    s = s.set_index(["hari_dinilai", "metode"])["hemat_%"]
    for kunci, hari in (("lengkap", "Hanya hari stok lengkap"), ("semua", "Semua hari")):
        for m, nama in (("utama", METODE["utama"]), ("asli", ASLI)):
            assert demo["simulasi"][kunci][m] == pytest.approx(s[hari, nama], abs=0.06)
    t = pd.read_csv(TABEL / "26_kestabilan_antar_masa.csv").query("acuan == @MENTAH")["hemat_%"]
    assert demo["masa"] == pytest.approx(t.tolist(), abs=0.06)


def test_pemilihan_deret_bisa_diulang():
    v = np.random.default_rng(1).random(1000)
    a, b = (pilih_deret(v, np.random.default_rng(7)) for _ in range(2))
    assert a == b and max(v[i] for k, i in a if k == 0) < min(v[i] for k, i in a if k == 4)


def test_angka_readme_sama_dengan_tabel():
    teks = (AKAR / "README.md").read_text(encoding="utf-8")
    t = lambda nama: pd.read_csv(TABEL / f"{nama}.csv")
    f = lambda x, d=1: f"{x:.{d}f}".replace(".", ",")
    nyata, buatan = (t(n).set_index("acuan") for n in ("16_akhir_nyata_hemat", "20_akhir_buatan_hemat"))
    baris = {"Kuantil 28 hari (aturan": "Kuantil 28 hari", "Penjualan minggu lalu": "Minggu lalu",
             "Rata-rata 4 minggu": "Rata-rata 4 minggu", "Model yang sama tanpa": "LightGBM, mentah"}
    for awal, acuan in baris.items():
        isi = next(b for b in teks.splitlines() if b.startswith(f"| {awal}"))
        for uji, sel in zip((nyata, buatan), isi.split("|")[2:4]):
            v = uji.loc[acuan, "hemat_%"]
            assert f"{f(abs(v))}% lebih {'murah' if v > 0 else 'mahal'}" in sel
    r = nyata.loc["Kuantil 28 hari"]
    assert f"dari {f(r['bawah'])}% sampai {f(r['atas'])}%" in teks

    arah = lambda v: f"{f(abs(v))}% lebih {'murah' if v > 0 else 'mahal'}"
    s = t("25_simulasi_biaya").set_index(["pemulihan_dilatih", "acuan", "metode", "hari_dinilai"])["hemat_%"]
    for awal, metode in (("Model utama", METODE["utama"]), ("Model yang belajar dari permintaan asli", ASLI)):
        v = s["lengkap", MENTAH, metode]
        assert f"| {awal} | {arah(v['Hanya hari stok lengkap'])} | {arah(v['Semua hari'])} |" in teks
    assert f"{arah(s['pola', MENTAH, METODE['utama'], 'Semua hari'])}, bukan" in teks

    k = t("17_akhir_nyata_stok").query("tingkat_aman == 0.75").set_index("metode")
    for awal, m in (("Model utama", "utama"), ("Model tanpa pemulihan", "mentah"), ("Kuantil 28 hari", "acuan")):
        r = k.loc[METODE[m]]
        assert f"| {awal} | {f(r['terlayani_%'])}% | {f(r['sisa_%'])}% |" in teks

    masa = t("26_kestabilan_antar_masa").groupby("acuan", sort=False)["hemat_%"].apply(list)
    a, b, c = masa["Kuantil 28 hari"]
    assert f"{f(a)}% saat validasi, {f(b)}% saat gladi bersih, dan {f(c)}% saat uji akhir" in teks
    a, b, c = masa[MENTAH]
    assert f"{arah(a)} saat validasi, {arah(b)} saat gladi bersih, sampai {arah(c)} saat uji akhir" in teks
    p = t("27_pembanding_tambahan").set_index("acuan")["hemat_%"]
    assert f"menyusut menjadi {f(p['Kuantil 28 hari dari permintaan pulihan + pola mingguan'])}%" in teks
    h = t("28_hemat_per_hari").query("acuan == 'Kuantil 28 hari'").groupby("masa")
    gladi, akhir = (h.get_group(m) for m in ("Gladi bersih", "Uji akhir"))
    assert f"({f(gladi['hemat_%'].min())}% sampai {f(gladi['hemat_%'].max())}%)" in teks
    assert f"dari {arah(akhir['hemat_%'].min())} sampai {arah(akhir['hemat_%'].max())}" in teks
    assert akhir.loc[akhir["andil_%"].idxmax(), "tanggal"] == "2024-06-30"
    assert f"Sebesar {f(akhir['andil_%'].max())}% dari penghematan" in teks
    s = t("29_tanpa_hari_terbaik").set_index(["masa", "acuan"])["hemat_tanpa_hari_terbaik_%"]
    assert f"Tanpa hari itu, keunggulannya {f(s['Uji akhir', 'Kuantil 28 hari'])}%" in teks
    for n, awal in ((18, "yaitu "), (22, "dinilai pada ")):
        info = t(f"{n}_akhir_{'nyata' if n == 18 else 'buatan'}_info")["hari_dinilai_%"].iloc[0]
        assert f"{awal}{f(info)}% hari uji" in teks

    w = t("04_uji_pemulihan").set_index(["skenario", "metode"])["WAPE_%"]["Pola habis nyata ditempel"]
    assert f"turun dari {f(w['Tanpa pemulihan'])}% menjadi {f(w['LightGBM'])}%" in teks
    assert f"sudah mencapai {f(w['Profil jam + kebiasaan'])}%" in teks
    d = t("01_ringkasan_data").set_index("ukuran")["nilai"]
    assert f"{f(d['Penjualan di luar jam buka'])}% dari total" in teks
    assert f"{f(d['Baris (hari toko-produk)'] / 1e6)} juta baris" in teks
    assert f"{d['Toko']:.0f} toko dan {d['Produk']:.0f} produk" in teks
    assert f"habis pada {f(d['Hari yang sempat habis'])}% hari" in teks
