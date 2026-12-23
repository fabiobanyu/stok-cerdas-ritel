import numpy as np
import pandas as pd

from src.data import JAM_BUKA, KUNCI, TABEL, muat
from src.gaya import BIRU, PUDAR, TINTA2, angka, kanvas, simpan


def ringkasan(df, jual, habis):
    buka = habis[:, JAM_BUKA].astype(bool)
    isi = [
        ("Baris (hari toko-produk)", len(df), "baris"),
        ("Deret toko-produk", df.groupby(KUNCI).ngroups, "deret"),
        ("Toko", df["store_id"].nunique(), "toko"),
        ("Produk", df["product_id"].nunique(), "produk"),
        ("Jam buka dengan stok habis", 100 * buka.mean(), "%"),
        ("Hari yang sempat habis", 100 * buka.any(1).mean(), "%"),
        ("Hari habis sepanjang jam buka", 100 * buka.all(1).mean(), "%"),
        ("Penjualan di luar jam buka",
         100 * (1 - jual[:, JAM_BUKA].sum(dtype="float64") / jual.sum(dtype="float64")), "%"),
        ("Baris dengan diskon bernilai 0", int((df["discount"] == 0).sum()), "baris"),
    ]
    return pd.DataFrame(isi, columns=["ukuran", "nilai", "satuan"])


def grafik_jam(habis):
    persen = 100 * habis.mean(0)
    fig, ax = kanvas("Stok paling sering habis di malam hari",
                     "Persentase catatan dengan stok habis menurut jam, 28 Mar-25 Jun 2024")
    warna = [BIRU if 6 <= j < 22 else PUDAR for j in range(24)]
    ax.bar(range(24), persen, width=0.72, color=warna)
    for j in (7, 20):
        ax.text(j, persen[j] + 0.8, f"{angka(persen[j])}%", ha="center", fontweight="bold")
    ax.set(xticks=range(0, 24, 2), xticklabels=[f"{j:02d}.00" for j in range(0, 24, 2)],
           ylabel="Stok habis (%)", ylim=(0, 48))
    ax.grid(axis="y")
    for x, w, t in ((0.60, BIRU, "Jam buka"), (0.74, PUDAR, "Di luar jam buka")):
        ax.text(x, 1.03, "\u25a0", color=w, transform=ax.transAxes)
        ax.text(x + 0.025, 1.03, t, color=TINTA2, transform=ax.transAxes)
    simpan(fig, "01_stok_habis_per_jam")
    return pd.DataFrame({"jam": range(24), "stok_habis_persen": persen})


def grafik_lama_habis(df, jual, habis):
    buka = habis[:, JAM_BUKA].astype(bool)
    d = df[KUNCI].assign(jual=jual[:, JAM_BUKA].sum(1), jam=buka.sum(1))
    d["indeks"] = 100 * d["jual"] / d.groupby(KUNCI)["jual"].transform("mean")
    t = d.groupby("jam").agg(indeks=("indeks", "mean"), hari=("indeks", "size")).reset_index()
    fig, ax = kanvas("Stok lebih sering habis justru pada hari ramai",
                     "Penjualan tercatat menurut lama stok habis, 100 = rata-rata tiap deret toko-produk")
    ax.plot(t["jam"], t["indeks"], color=BIRU, lw=2, marker="o", ms=8, mec="white", mew=2)
    for j in (0, 2, 16):
        n = t.loc[t["jam"] == j, "indeks"].iat[0]
        ax.annotate(angka(n, 0), (j, n), (0, 11), textcoords="offset points",
                    ha="center", fontweight="bold")
    ax.set(xticks=range(0, 17, 2), xlabel="Jumlah jam habis dalam 16 jam buka",
           ylabel="Indeks penjualan tercatat", ylim=(0, t["indeks"].max() * 1.18))
    ax.grid(axis="y")
    simpan(fig, "02_lama_habis_vs_penjualan")
    return t


def jalankan():
    df, jual, habis = muat("train")
    TABEL.mkdir(parents=True, exist_ok=True)
    hasil = {
        "01_ringkasan_data": ringkasan(df, jual, habis),
        "02_stok_habis_per_jam": grafik_jam(habis),
        "03_lama_habis_vs_penjualan": grafik_lama_habis(df, jual, habis),
    }
    for nama, t in hasil.items():
        t.round(3).to_csv(TABEL / f"{nama}.csv", index=False)
    return hasil


if __name__ == "__main__":
    for t in jalankan().values():
        print(t.round(2).to_string(index=False), "\n")
