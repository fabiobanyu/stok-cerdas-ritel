"""Validasi prakiraan pada 12-25 Jun 2024. Data uji akhir tidak dibuka di sini."""
import sys

import numpy as np
import pandas as pd

from src.data import AKHIR_LATIH, JAM_BUKA, KUNCI, OLAHAN, SEED, TABEL, muat
from src.pemulihan import nomor_deret, stok_terbatas
from src.prakiraan import (
    HORIZON, KUANTIL, ModelKuantil, ambil, aturan_sederhana, biaya, buat_fitur, buat_panel, susun_latih,
)
from src.uji_pemulihan import N_HARI, SKENARIO, Konteks, latih_lgbm

PRODUK_KHUSUS = (267, 589)  # diskon hampir selalu 0, penjualan 11-15 kali rata-rata
JENDELA, KUAT = 14, 8.0     # hasil pilihan tahap 2
UTAMA = "LightGBM, dipulihkan + ketidakpastian"
ASAL_LATIH = tuple(range(33, 69, 5))
ASAL_VALIDASI = (75, 82)    # 11 dan 18 Jun


def muat_bersih(split="train"):
    df, jual, habis = muat(split)
    pakai = ~df["product_id"].isin(PRODUK_KHUSUS).to_numpy()
    return (df[pakai].reset_index(drop=True), jual[pakai][:, JAM_BUKA].astype("float64"),
            habis[pakai][:, JAM_BUKA].astype(bool))


def pulihkan_riwayat(df, jual, hilang, akhir, rng, n_latih=400_000):
    """Permintaan harian; hari lengkap tetap apa adanya, hasil tidak di bawah yang tercatat.

    Mengembalikan (taksiran rata-rata, taksiran dengan ketidakpastian). Yang kedua hanya untuk
    sasaran latih: tanpa itu, hari yang dipulihkan tampak terlalu tenang dan kuantil atas meleset.
    """
    k = Konteks(df, jual, hilang, nomor_deret(df), akhir)
    k.atur_jendela(JENDELA)
    calon = np.flatnonzero(k.lalu & k.lengkap & (jual.sum(1) > 0))
    calon = rng.permutation(calon)
    sisih, latih = calon[:60_000], calon[60_000:60_000 + n_latih]
    model = latih_lgbm(k, latih, KUAT, rng)
    b = np.flatnonzero(hilang.any(1))
    x, _ = k.fitur(b, hilang[b], KUAT)
    rata = jual.sum(1)
    acak = rata.copy()
    taksir = np.maximum(model.predict(x), 0)
    catat = x["tercatat"].to_numpy()
    goyang = _rasio_galat(k, model, sisih, taksir, rng)
    rata[b] = np.maximum(rata[b], catat + taksir)
    acak[b] = np.maximum(acak[b], catat + taksir * goyang)
    return rata, acak


def _rasio_galat(k, model, sisih, taksir, rng, n_kelas=20):
    """Contoh acak rasio (asli / taksiran) dari hari yang disisihkan, per kelas besar taksiran."""
    asli, duga = [], []
    for sk, baris in zip(SKENARIO, np.array_split(sisih, 2)):
        b, h = k.sembunyikan(baris, sk, rng)
        x, total = k.fitur(b, h, KUAT)
        asli.append(total - x["tercatat"].to_numpy())
        duga.append(np.maximum(model.predict(x), 0))
    asli, duga = np.concatenate(asli), np.maximum(np.concatenate(duga), 0.02)
    batas = np.quantile(duga, np.linspace(0, 1, n_kelas + 1)[1:-1])
    kelas, kelas_baru = np.searchsorted(batas, duga), np.searchsorted(batas, taksir)
    hasil = np.ones(len(taksir))
    for c in range(n_kelas):
        di = kelas_baru == c
        hasil[di] = rng.choice((asli / duga)[kelas == c], di.sum())
    return hasil


def bandingkan(panel_metode, panel_mentah, asli, nilai, n_maks, rng):
    """`asli` dan `nilai` berupa matriks deret x hari: permintaan pembanding dan hari yang dinilai."""
    kumpulan, model = {}, {}
    for nama, (p, sasaran) in panel_metode.items():
        x = susun_latih(p, ASAL_LATIH, rng, n_maks)
        model[nama] = ModelKuantil().latih(x, ambil(sasaran, x))
    xs = []
    for asal in ASAL_VALIDASI:
        x = buat_fitur(panel_mentah, asal)
        xs.append(x[["deret", "indeks_hari", "horizon"]])
        for nama, v in aturan_sederhana(panel_mentah, asal).items():
            kumpulan.setdefault(nama, []).append(v)
        for nama, (p, _) in panel_metode.items():
            if nama == "LightGBM, dipulihkan":
                v = aturan_sederhana(p, asal)["Kuantil 28 hari"]
                kumpulan.setdefault("Kuantil 28 hari, dipulihkan", []).append(v)
            kumpulan.setdefault(nama, []).append(model[nama].prakirakan(buat_fitur(p, asal)))
    x = pd.concat(xs, ignore_index=True)
    pakai = ambil(nilai, x)
    y = ambil(asli, x)[pakai]
    return x[pakai].reset_index(drop=True), y, {n: np.concatenate(v)[pakai] for n, v in kumpulan.items()}, model


def rangkum(y, hasil):
    baris = []
    for nama, v in hasil.items():
        tengah = v[:, KUANTIL.index(0.5)]
        b = {"metode": nama, "WAPE_%": 100 * np.abs(tengah - y).sum() / y.sum(),
             "WPE_%": 100 * (tengah - y).sum() / y.sum()}
        for i, q in enumerate(KUANTIL):
            b[f"biaya_q{int(q * 100)}"] = 100 * biaya(v[:, i], y, q).sum() / y.sum()
        b["biaya_rata"] = np.mean([b[f"biaya_q{int(q * 100)}"] for q in KUANTIL])
        for i, q in enumerate(KUANTIL):
            b[f"cakupan_q{int(q * 100)}"] = 100 * (y <= v[:, i] + 1e-9).mean()
        baris.append(b)
    return pd.DataFrame(baris)


def hemat(y, hasil, toko, acuan, metode, rng, n=1000):
    """Persen penghematan biaya terhadap acuan, selang 95% dari bootstrap per toko."""
    def total(v):
        return sum(biaya(v[:, i], y, q) for i, q in enumerate(KUANTIL))
    g = pd.DataFrame({"t": toko, "a": total(hasil[acuan]), "m": total(hasil[metode])})
    g = g.groupby("t").sum().to_numpy()
    s = g[rng.integers(0, len(g), (n, len(g)))].sum(1)
    lo, hi = np.percentile(100 * (1 - s[:, 1] / s[:, 0]), [2.5, 97.5])
    return {"metode": metode, "acuan": acuan,
            "hemat_%": 100 * (1 - g[:, 1].sum() / g[:, 0].sum()), "bawah": lo, "atas": hi}


PASANGAN = [(UTAMA, a) for a in ("Kuantil 28 hari", "Kuantil 28 hari, dipulihkan",
                                  "LightGBM, mentah", "LightGBM, dipulihkan")]


def uji_nyata():
    rng = np.random.default_rng(SEED)
    df, jual, hilang = muat_bersih()
    pulih, acak = pulihkan_riwayat(df, jual, hilang, AKHIR_LATIH, rng)
    mentah_p = buat_panel(df, jual.sum(1), hilang, N_HARI)
    pulih_p = buat_panel(df, pulih, hilang, N_HARI)
    lengkap = mentah_p.habis == 0
    x, y, hasil, model = bandingkan(
        {"LightGBM, mentah": (mentah_p, mentah_p.permintaan),
         "LightGBM, dipulihkan": (pulih_p, pulih_p.permintaan),
         UTAMA: (pulih_p, acak.reshape(-1, N_HARI))},
        mentah_p, mentah_p.permintaan, lengkap, 400_000, rng)
    toko = mentah_p.statis["store_id"].to_numpy()[x["deret"]]
    tabel = rangkum(y, hasil)
    selang = pd.DataFrame([hemat(y, hasil, toko, a, m, rng) for m, a in PASANGAN])
    simpan_tabel({"10_validasi_nyata": tabel, "11_hemat_validasi_nyata": selang})
    f = model[UTAMA].prakirakan(buat_fitur(pulih_p, ASAL_VALIDASI[0]))
    f = f.reshape(HORIZON, -1, len(KUANTIL)).transpose(1, 0, 2)
    np.savez_compressed(OLAHAN / "validasi_nyata.npz", prakiraan=f.astype("float32"),
                        toko=mentah_p.statis["store_id"], produk=mentah_p.statis["product_id"],
                        pulih=pulih_p.permintaan.astype("float32"),
                        mentah=mentah_p.permintaan.astype("float32"),
                        habis=mentah_p.habis.astype("float32"))
    return {"tabel": tabel, "selang": selang, "hari_dinilai": len(y),
            "mentah": mentah_p, "pulih": pulih_p, "model": model[UTAMA]}


def dunia_buatan(rng, n_deret=12_000, sasaran=0.44):
    """Deret yang paling jarang habis; stoknya dibatasi buatan sampai sekitar 44% hari sempat habis."""
    df, jual, hilang = muat_bersih()
    no = nomor_deret(df)
    porsi = hilang.any(1).reshape(-1, N_HARI).mean(1)
    pakai = np.isin(no, np.argsort(porsi, kind="stable")[:n_deret])
    df, jual, hilang = df[pakai].reset_index(drop=True), jual[pakai], hilang[pakai]
    total = jual.sum(1)
    rata = total.reshape(-1, N_HARI).mean(1).repeat(N_HARI)
    acak = np.exp(rng.normal(0, 0.35, len(df)))
    bawah, atas = 0.3, 4.0
    for _ in range(18):  # cari kelonggaran stok yang menghasilkan porsi hari habis sasaran
        c = (bawah + atas) / 2
        tutup = stok_terbatas(jual, np.maximum(c * rata * acak, 0.1))
        if tutup.any(1).mean() > sasaran:
            bawah = c
        else:
            atas = c
    return df, jual, hilang, tutup, c


def uji_buatan():
    rng = np.random.default_rng(SEED)
    df, jual, hilang, tutup, c = dunia_buatan(rng)
    tampak, status = jual * ~tutup, hilang | tutup
    pulih, acak = pulihkan_riwayat(df, tampak, status, AKHIR_LATIH, rng, 200_000)
    mentah_p = buat_panel(df, tampak.sum(1), status, N_HARI)
    pulih_p = buat_panel(df, pulih, status, N_HARI)
    asli_p = buat_panel(df, jual.sum(1), hilang, N_HARI)
    x, y, hasil, _ = bandingkan(
        {"LightGBM, mentah": (mentah_p, mentah_p.permintaan),
         "LightGBM, dipulihkan": (pulih_p, pulih_p.permintaan),
         UTAMA: (pulih_p, acak.reshape(-1, N_HARI)),
         "LightGBM, permintaan asli": (asli_p, asli_p.permintaan)},
        mentah_p, asli_p.permintaan, asli_p.habis == 0, 300_000, rng)
    toko = asli_p.statis["store_id"].to_numpy()[x["deret"]]
    tabel = rangkum(y, hasil)
    selang = pd.DataFrame([hemat(y, hasil, toko, a, m, rng) for m, a in PASANGAN])
    info = pd.DataFrame([{"deret": df.groupby(KUNCI).ngroups, "hari_dinilai": len(y),
                          "hari_habis_buatan_%": 100 * tutup.any(1).mean(), "kelonggaran_stok": c}])
    simpan_tabel({"12_validasi_buatan": tabel, "13_hemat_validasi_buatan": selang,
                  "14_info_dunia_buatan": info})
    return {"tabel": tabel, "selang": selang, "info": info}


def simpan_tabel(isi):
    for n, t in isi.items():
        t.round(3).to_csv(TABEL / f"{n}.csv", index=False)


if __name__ == "__main__":
    h = {"nyata": uji_nyata, "buatan": uji_buatan}[sys.argv[1]]()
    for n in ("tabel", "selang", "info", "hari_dinilai"):
        if n in h:
            print(h[n].round(2).to_string(index=False) if hasattr(h[n], "round") else h[n], "\n")
