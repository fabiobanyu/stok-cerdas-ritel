from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.data import SEED

HORIZON = 7
KUANTIL = (0.5, 0.6, 0.7, 0.8, 0.9)
KATEGORI = ["city_id", "first_category_id", "second_category_id", "hari"]


@dataclass
class Panel:
    """Baris = deret toko-produk, kolom = hari."""
    permintaan: np.ndarray
    habis: np.ndarray      # porsi jam buka dengan stok habis
    diskon: np.ndarray
    aktivitas: np.ndarray
    libur: np.ndarray
    hari: np.ndarray       # 0 = Senin
    statis: pd.DataFrame


def buat_panel(df, permintaan, hilang, n_hari):
    m = lambda x: np.asarray(x, dtype="float64").reshape(-1, n_hari)
    diskon = m(df["discount"])
    diskon = np.where(diskon == 0, 1.0, diskon)
    statis = df.iloc[::n_hari][["store_id", "product_id", "city_id", "first_category_id",
                                "second_category_id"]].reset_index(drop=True)
    return Panel(m(permintaan), m(hilang.mean(1)), diskon, m(df["activity_flag"]),
                 m(df["holiday_flag"]), df["dt"].dt.dayofweek.to_numpy()[:n_hari], statis)


def _tren_kelompok(p, asal, kelompok):
    baru = np.bincount(kelompok, p.permintaan[:, asal - 6:asal + 1].mean(1))
    lama = np.bincount(kelompok, p.permintaan[:, asal - 27:asal + 1].mean(1))
    return (baru / np.maximum(lama, 1e-6))[kelompok]


def buat_fitur(p, asal, deret=None):
    """Fitur untuk 7 hari setelah indeks hari `asal`. Permintaan setelah `asal` tidak dibaca.

    Diskon, aktivitas, dan libur hari sasaran dianggap sudah direncanakan toko.
    """
    deret = np.arange(len(p.permintaan)) if deret is None else deret
    lalu = p.permintaan[deret, asal - 27:asal + 1]
    diskon, aktif = p.diskon[deret], p.aktivitas[deret]
    tingkat = lalu.mean(1) + 0.05
    promo = diskon[:, asal - 27:asal + 1] < 0.9
    dasar = pd.DataFrame({
        "tingkat": tingkat,
        "rata7": lalu[:, -7:].mean(1) / tingkat,
        "rata14": lalu[:, -14:].mean(1) / tingkat,
        "ragam28": lalu.std(1) / tingkat,
        "k80_28": np.quantile(lalu, 0.8, axis=1) / tingkat,
        "terakhir": lalu[:, -1] / tingkat,
        "saat_promo": ((lalu * promo).sum(1) + 2 * tingkat) / (promo.sum(1) + 2) / tingkat,
        "habis14": p.habis[deret, asal - 13:asal + 1].mean(1),
        "diskon28": diskon[:, asal - 27:asal + 1].mean(1),
        "aktif28": aktif[:, asal - 27:asal + 1].mean(1),
        "tren_produk": _tren_kelompok(p, asal, p.statis["product_id"].to_numpy())[deret],
        "tren_toko": _tren_kelompok(p, asal, p.statis["store_id"].to_numpy())[deret],
    })
    for c in ("city_id", "first_category_id", "second_category_id"):
        dasar[c] = p.statis[c].to_numpy()[deret]
    potong = []
    for h in range(1, HORIZON + 1):
        t = asal + h
        lag = lalu[:, [27 + h - 7 * i for i in range(1, 5)]] / tingkat[:, None]
        potong.append(dasar.assign(
            horizon=h, hari=p.hari[t], lag1=lag[:, 0], lag2=lag[:, 1], lag_rata=lag.mean(1),
            diskon=diskon[:, t], beda_diskon=diskon[:, t] - dasar["diskon28"].to_numpy(),
            aktif=aktif[:, t], libur=p.libur[deret, t], deret=deret, indeks_hari=t))
    return pd.concat(potong, ignore_index=True)


def ambil(matriks, x):
    return matriks[x["deret"].to_numpy(), x["indeks_hari"].to_numpy()]


def susun_latih(p, asal_list, rng, n_maks, buang_penuh=True):
    potong = [buat_fitur(p, a) for a in asal_list]
    x = pd.concat(potong, ignore_index=True)
    if buang_penuh:  # hari habis sepanjang jam buka tidak memberi informasi permintaan
        x = x[ambil(p.habis, x) < 1]
    if len(x) > n_maks:
        x = x.iloc[np.sort(rng.choice(len(x), n_maks, replace=False))]
    return x.reset_index(drop=True)


class ModelKuantil:
    """Satu LightGBM per kuantil. Sasaran dibagi tingkat penjualan deret supaya sebanding."""

    def __init__(self, kuantil=KUANTIL, **ubah):
        self.kuantil = tuple(kuantil)
        self.param = dict(n_estimators=120, learning_rate=0.15, num_leaves=31,
                          min_child_samples=200, subsample=0.8, subsample_freq=1,
                          colsample_bytree=0.8, max_bin=127, random_state=SEED,
                          n_jobs=6, verbose=-1) | ubah

    def latih(self, x, y):
        t = x["tingkat"].to_numpy()
        x = x.drop(columns=["deret", "indeks_hari"])
        self.kolom = list(x.columns)
        self.model = [lgb.LGBMRegressor(objective="quantile", alpha=q, **self.param).fit(
            x, y / t, sample_weight=t, categorical_feature=KATEGORI) for q in self.kuantil]
        return self

    def prakirakan(self, x):
        t = x["tingkat"].to_numpy()[:, None]
        hasil = np.column_stack([m.predict(x[self.kolom]) for m in self.model])
        return np.sort(np.maximum(hasil, 0), axis=1) * t


def aturan_sederhana(p, asal, kuantil=KUANTIL):
    """Urutan baris sama dengan buat_fitur: horizon 1 untuk semua deret, lalu horizon 2, dst."""
    d, nq = p.permintaan, len(kuantil)
    minggu = np.concatenate([d[:, asal + h - 7] for h in range(1, HORIZON + 1)])
    rata = np.concatenate([d[:, [asal + h - 7 * i for i in range(1, 5)]].mean(1)
                           for h in range(1, HORIZON + 1)])
    k28 = np.quantile(d[:, asal - 27:asal + 1], kuantil, axis=1).T
    return {
        "Minggu lalu": np.repeat(minggu[:, None], nq, 1),
        "Rata-rata 4 minggu": np.repeat(rata[:, None], nq, 1),
        "Kuantil 28 hari": np.tile(k28, (HORIZON, 1)),
    }


def biaya(stok, permintaan, q):
    """Biaya per hari dengan Cu + Co = 1, sehingga Cu = q dan Co = 1 - q."""
    kurang = np.maximum(permintaan - stok, 0)
    lebih = np.maximum(stok - permintaan, 0)
    return q * kurang + (1 - q) * lebih
