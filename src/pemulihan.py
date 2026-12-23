import numpy as np
import pandas as pd

from src.data import KUNCI

FITUR = [
    "tercatat", "porsi_ada", "porsi_hilang", "jam_hilang", "kebiasaan",
    "taksiran_profil", "discount", "activity_flag", "holiday_flag", "hari",
    "avg_temperature", "precpt", "first_category_id", "second_category_id",
]


def profil_jam(jual, lengkap, produk, kategori, k=50.0):
    """Porsi penjualan tiap jam; produk jarang laku ditarik ke profil kategorinya."""
    n_p, n_k = produk.max() + 1, kategori.max() + 1
    per_p = np.zeros((n_p, jual.shape[1]))
    per_k = np.zeros((n_k, jual.shape[1]))
    np.add.at(per_p, produk[lengkap], jual[lengkap])
    np.add.at(per_k, kategori[lengkap], jual[lengkap])
    umum = per_k.sum(0) / per_k.sum()
    per_k = (per_k + k * umum) / (per_k.sum(1, keepdims=True) + k)
    induk = np.zeros(n_p, dtype=int)
    induk[produk] = kategori
    return (per_p + k * per_k[induk]) / (per_p.sum(1, keepdims=True) + k)


def ringkas(jual, hilang, porsi):
    ada = ~hilang
    return (jual * ada).sum(1), (porsi * ada).sum(1), (porsi * hilang).sum(1)


def kebiasaan_deret(tercatat, porsi_ada, n_hari, akhir, jendela):
    """Permintaan harian rata-rata pada `jendela` hari sebelumnya (s.d. indeks hari `akhir`).

    Baris harus urut deret lalu tanggal. Hari itu sendiri tidak pernah dipakai.
    """
    a, b = tercatat.reshape(-1, n_hari), porsi_ada.reshape(-1, n_hari)
    nol = np.zeros((len(a), 1))
    ka = np.concatenate([nol, np.cumsum(a, 1)], 1)
    kb = np.concatenate([nol, np.cumsum(b, 1)], 1)
    hari = np.arange(n_hari)
    ujung = np.minimum(hari, akhir + 1)
    awal = ujung - jendela
    kurang = awal < 0  # hari-hari pertama memakai blok awal tanpa dirinya
    awal, ujung = np.where(kurang, 0, awal), np.where(kurang, min(jendela, akhir + 1), ujung)
    sendiri = kurang & (hari < ujung)
    jml_a = ka[:, ujung] - ka[:, awal] - a * sendiri
    jml_b = kb[:, ujung] - kb[:, awal] - b * sendiri
    umum = ka[:, akhir + 1].sum() / kb[:, akhir + 1].sum()
    return ((jml_a + umum) / (jml_b + 1.0)).ravel()


def pulihkan_profil(tercatat, porsi_ada, porsi_hilang, kebiasaan, kuat=0.0):
    """kuat=0: murni profil jam. kuat>0: ditarik ke kebiasaan deret."""
    pembagi = kuat + porsi_ada
    aman = pembagi > 1e-6
    laju = np.where(
        aman, (kuat * kebiasaan + tercatat) / np.where(aman, pembagi, 1.0), kebiasaan
    )
    return tercatat + laju * porsi_hilang


def tempel_pola(hilang_nyata, deret, sasaran, rng):
    """Pola habis dari hari lain pada deret yang sama ditempel ke hari sasaran."""
    donor = np.flatnonzero(hilang_nyata.any(1))
    donor = donor[np.argsort(deret[donor], kind="stable")]
    batas = np.searchsorted(deret[donor], np.arange(deret.max() + 2))
    awal, akhir = batas[deret[sasaran]], batas[deret[sasaran] + 1]
    acak = (rng.random(len(sasaran)) * (akhir - awal)).astype(int)
    pilih = np.where(akhir > awal, awal + acak, rng.integers(0, len(donor), len(sasaran)))
    return hilang_nyata[donor[pilih]]


def stok_terbatas(jual, stok):
    """Stok sebesar `stok`; jam setelah stok terjual habis dianggap hilang."""
    kumulatif = np.cumsum(jual, axis=1)
    sebelum = np.concatenate([np.zeros((len(jual), 1)), kumulatif[:, :-1]], axis=1)
    return sebelum >= stok[:, None] - 1e-6


def tabel_fitur(df, tercatat, porsi_ada, porsi_hilang, jam_hilang, kebiasaan, kuat):
    x = df[["discount", "activity_flag", "holiday_flag", "avg_temperature", "precpt",
            "first_category_id", "second_category_id"]].reset_index(drop=True)
    x["hari"] = df["dt"].dt.dayofweek.to_numpy()
    x["tercatat"], x["porsi_ada"], x["porsi_hilang"] = tercatat, porsi_ada, porsi_hilang
    x["jam_hilang"], x["kebiasaan"] = jam_hilang, kebiasaan
    x["taksiran_profil"] = pulihkan_profil(tercatat, porsi_ada, porsi_hilang, kebiasaan, kuat)
    return x[FITUR]


def nomor_deret(df):
    return df.groupby(KUNCI, sort=True).ngroup().to_numpy()


def ukur(taksiran, asli):
    selisih = taksiran - asli
    return {
        "WAPE_%": 100 * np.abs(selisih).sum() / asli.sum(),
        "WPE_%": 100 * selisih.sum() / asli.sum(),
    }
