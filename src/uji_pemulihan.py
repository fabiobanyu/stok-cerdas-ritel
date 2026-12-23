"""Uji sensor buatan: sembunyikan jam pada hari lengkap, lalu bandingkan taksiran dengan nilai asli."""
import lightgbm as lgb
import numpy as np
import pandas as pd

from src.data import AKHIR_LATIH, JAM_BUKA, KUNCI, SEED, TABEL, muat
from src.gaya import BIRU, PUDAR, TINTA2, angka, kanvas, simpan
from src.pemulihan import (
    kebiasaan_deret, nomor_deret, profil_jam, pulihkan_profil, ringkas,
    stok_terbatas, tabel_fitur, tempel_pola, ukur,
)

N_LATIH, N_UJI = 600_000, 300_000
KUAT = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
JENDELA = (14, 28, 76)
N_HARI = 90
METODE = ["Tanpa pemulihan", "Profil jam", "Profil jam + kebiasaan", "LightGBM"]
DASAR = ("tercatat", "porsi_ada", "porsi_hilang", "kebiasaan")
SKENARIO = {"pola": "Pola habis nyata ditempel", "stok": "Stok terbatas"}


def siapkan():
    df, jual, habis = muat("train")
    jual, hilang = jual[:, JAM_BUKA].astype("float64"), habis[:, JAM_BUKA].astype(bool)
    return df, jual, hilang, nomor_deret(df)


class Konteks:
    """Profil, stok tiruan, dan model hanya dari hari s.d. `akhir`.

    Kebiasaan memakai hari-hari sebelum hari yang dipulihkan, karena catatannya sudah ada.
    """

    def __init__(self, df, jual, hilang, deret, akhir):
        self.df, self.jual, self.hilang, self.deret = df, jual, hilang, deret
        self.lalu = (df["dt"] <= akhir).to_numpy()
        self.lengkap = ~hilang.any(1)
        produk = df["product_id"].to_numpy()
        kategori = df["third_category_id"].to_numpy()
        self.profil = profil_jam(jual, self.lalu & self.lengkap, produk, kategori)
        self.porsi = self.profil[produk]
        catat, ada, _ = ringkas(jual, hilang, self.porsi)
        self.catat, self.ada = catat, ada
        self.atur_jendela(28)
        total = pd.Series(np.where(self.lalu & self.lengkap, jual.sum(1), np.nan))
        median = total.groupby(deret).transform("median").to_numpy()
        self.stok = np.maximum(np.where(np.isnan(median), self.kebiasaan, median), 0.1)

    def atur_jendela(self, jendela):
        self.kebiasaan = kebiasaan_deret(self.catat, self.ada, N_HARI, N_HARI - 1, jendela)

    def sembunyikan(self, baris, skenario, rng):
        if skenario == "pola":
            h = tempel_pola(self.hilang & self.lalu[:, None], self.deret, baris, rng)
        else:
            h = stok_terbatas(self.jual[baris], self.stok[baris])
        pakai = h.any(1)
        return baris[pakai], h[pakai]

    def fitur(self, baris, h, kuat):
        c, a, p = ringkas(self.jual[baris], h, self.porsi[baris])
        x = tabel_fitur(self.df.iloc[baris], c, a, p, h.sum(1), self.kebiasaan[baris], kuat)
        return x, self.jual[baris].sum(1)


def pilih_pengaturan(k, baris, rng):
    skor = []
    samaran = {sk: k.sembunyikan(baris, sk, rng) for sk in SKENARIO}
    for jendela in JENDELA:
        k.atur_jendela(jendela)
        for sk, (b, h) in samaran.items():
            x, asli = k.fitur(b, h, 0.0)
            dasar = [x[c].to_numpy() for c in DASAR]
            for w in KUAT:
                skor.append({"skenario": sk, "jendela": jendela, "kuat": w,
                             **ukur(pulihkan_profil(*dasar, w), asli)})
    s = pd.DataFrame(skor)
    jendela, kuat = s.groupby(["jendela", "kuat"])["WAPE_%"].mean().idxmin()
    k.atur_jendela(jendela)
    return jendela, kuat, s


def latih_lgbm(k, baris, kuat, rng):
    bagian = np.array_split(rng.permutation(baris), 2)
    xs, ys = [], []
    for sk, b in zip(SKENARIO, bagian):
        b, h = k.sembunyikan(b, sk, rng)
        x, asli = k.fitur(b, h, kuat)
        xs.append(x)
        ys.append(asli - x["tercatat"].to_numpy())
    x, y = pd.concat(xs, ignore_index=True), np.concatenate(ys)
    m = lgb.LGBMRegressor(
        objective="tweedie", tweedie_variance_power=1.3, n_estimators=400, learning_rate=0.05,
        num_leaves=63, min_child_samples=200, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, random_state=SEED, n_jobs=6, verbose=-1)
    return m.fit(x, np.maximum(y, 0))


def taksir(x, kuat, model):
    dasar = [x[c].to_numpy() for c in DASAR]
    return {
        METODE[0]: dasar[0],
        METODE[1]: pulihkan_profil(*dasar),
        METODE[2]: pulihkan_profil(*dasar, kuat),
        METODE[3]: dasar[0] + np.maximum(model.predict(x), 0),
    }


def selang_toko(a, b, asli, toko, rng, n=1000):
    """Selang 95% selisih WAPE (a - b) dengan bootstrap per toko."""
    g = pd.DataFrame({"t": toko, "s": np.abs(a - asli) - np.abs(b - asli), "y": asli})
    g = g.groupby("t").sum().to_numpy()
    i = rng.integers(0, len(g), (n, len(g)))
    return np.percentile(100 * g[i, 0].sum(1) / g[i, 1].sum(1), [2.5, 97.5])


def grafik(hasil):
    fig, ax = kanvas("Taksiran terbaik memangkas galat lebih dari separuh",
                     "WAPE pada hari lengkap yang sebagian jamnya disembunyikan (makin kecil makin baik)")
    y = np.arange(len(METODE))[::-1]
    for geser, warna, (sk, nama) in zip((0.19, -0.19), (BIRU, PUDAR), SKENARIO.items()):
        t = hasil[hasil["skenario"] == nama].set_index("metode").loc[METODE, "WAPE_%"]
        ax.barh(y + geser, t, height=0.34, color=warna, label=nama)
        for yy, v in zip(y + geser, t):
            ax.text(v + 0.4, yy, f"{angka(v)}%", va="center")
    ax.set(yticks=y, yticklabels=METODE, xlabel="WAPE (%)",
           xlim=(0, hasil["WAPE_%"].max() * 1.15))
    ax.grid(axis="x")
    fig.subplots_adjust(left=0.22, top=0.77)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.4, 0.99), ncol=2,
              labelcolor=TINTA2)
    simpan(fig, "03_uji_pemulihan", "Validasi 12-25 Jun 2024.")


def tak_tercatat(k, kuat, model):
    """Taksiran permintaan yang tidak tercatat pada seluruh hari yang benar-benar habis."""
    b = np.flatnonzero(k.hilang.any(1))
    x, _ = k.fitur(b, k.hilang[b], kuat)
    total = k.jual.sum()
    penuh = k.hilang[b].all(1)
    sudah = (k.jual[b] * k.hilang[b]).sum(1) + x["tercatat"].to_numpy()
    return pd.DataFrame([
        {"metode": m, "semua_hari_habis_%": 100 * (v - sudah).sum() / total,
         "tanpa_hari_habis_penuh_%": 100 * (v - sudah)[~penuh].sum() / total}
        for m, v in taksir(x, kuat, model).items() if m in METODE[2:]])


def jalankan():
    rng = np.random.default_rng(SEED)
    df, jual, hilang, deret = siapkan()
    k = Konteks(df, jual, hilang, deret, AKHIR_LATIH)
    isi = jual.sum(1) > 0
    latih = np.flatnonzero(k.lalu & k.lengkap & isi)
    uji = np.flatnonzero(~k.lalu & k.lengkap & isi)
    latih = rng.choice(latih, N_LATIH + 100_000, replace=False)
    uji = rng.choice(uji, min(N_UJI, len(uji)), replace=False)

    jendela, kuat, tabel_kuat = pilih_pengaturan(k, latih[N_LATIH:], rng)
    model = latih_lgbm(k, latih[:N_LATIH], kuat, rng)

    cek = []
    for sk, nama in SKENARIO.items():
        for masa, baris in (("latih (disisihkan)", latih[N_LATIH:]), ("validasi", uji)):
            b, h = k.sembunyikan(baris, sk, rng)
            x, asli = k.fitur(b, h, kuat)
            cek += [{"skenario": nama, "masa": masa, "metode": m, **ukur(v, asli)}
                    for m, v in taksir(x, kuat, model).items() if m in METODE[2:]]
    cek = pd.DataFrame(cek)

    baris_hasil, selang = [], []
    for sk, nama in SKENARIO.items():
        b, h = k.sembunyikan(uji, sk, rng)
        x, asli = k.fitur(b, h, kuat)
        t = taksir(x, kuat, model)
        for m, v in t.items():
            baris_hasil.append({"skenario": nama, "metode": m, "hari_uji": len(b), **ukur(v, asli)})
        toko = df["store_id"].to_numpy()[b]
        for m in METODE[:3]:
            lo, hi = selang_toko(t[m], t[METODE[3]], asli, toko, rng)
            selang.append({"skenario": nama, "pembanding": m, "selisih_WAPE_bawah": lo,
                           "selisih_WAPE_atas": hi})
    hasil = pd.DataFrame(baris_hasil)
    selang = pd.DataFrame(selang)
    penting = pd.DataFrame({"fitur": model.feature_name_,
                            "gain": model.booster_.feature_importance("gain")})
    penting["gain_%"] = 100 * penting.pop("gain") / model.booster_.feature_importance("gain").sum()
    nyata = tak_tercatat(k, kuat, model)
    TABEL.mkdir(parents=True, exist_ok=True)
    for n, t in {"09_taksiran_tak_tercatat": nyata, "04_uji_pemulihan": hasil, "05_selang_selisih_pemulihan": selang,
                 "06_pilihan_pengaturan": tabel_kuat,
                 "08_cek_bias_antar_masa": cek,
                 "07_fitur_penting_pemulihan": penting.sort_values("gain_%", ascending=False)}.items():
        t.round(3).to_csv(TABEL / f"{n}.csv", index=False)
    grafik(hasil)
    return {"jendela": jendela, "kuat": kuat, "hasil": hasil, "selang": selang, "cek": cek,
            "pengaturan": tabel_kuat, "nyata": nyata, "konteks": k, "model": model}


if __name__ == "__main__":
    for nama, t in jalankan().items():
        if nama not in ("konteks", "model"):
            print(nama, t if np.isscalar(t) else "\n" + t.round(2).to_string(index=False), "\n")
