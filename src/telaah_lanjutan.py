"""Telaah setelah uji akhir. Tidak dipakai memilih atau mengubah model.

python -m src.telaah_lanjutan simulasi lengkap|pola   (masa validasi, stok habis buatan)
python -m src.telaah_lanjutan tulis                   (tabel 24-29)
"""
import sys

import numpy as np
import pandas as pd

from src import uji_pemulihan, uji_prakiraan
from src.data import AKHIR_LATIH, OLAHAN, SEED, TABEL
from src.prakiraan import KUANTIL, ambil, biaya, buat_panel
from src.uji_pemulihan import N_HARI
from src.uji_prakiraan import UTAMA, bandingkan, dunia_buatan, hemat, pulihkan_riwayat

MENTAH, ASLI = "LightGBM, mentah", "LightGBM, permintaan asli"
KELOMPOK = {"Stok lengkap": (0, 0), "Habis 1-2 jam": (1, 2), "Habis 3-15 jam": (3, 15), "Semua hari": (0, 16)}


def simulasi(cara):
    """Sama dengan uji_buatan. `pola`: pemulihan tidak pernah dilatih dengan skenario stok terbatas."""
    if cara == "pola":
        uji_pemulihan.SKENARIO = uji_prakiraan.SKENARIO = {"pola": uji_pemulihan.SKENARIO["pola"]}
    rng = np.random.default_rng(SEED)
    df, jual, hilang, tutup, _ = dunia_buatan(rng)
    tampak, status = jual * ~tutup, hilang | tutup
    pulih, acak = pulihkan_riwayat(df, tampak, status, AKHIR_LATIH, rng, 200_000)
    mentah_p = buat_panel(df, tampak.sum(1), status, N_HARI)
    pulih_p = buat_panel(df, pulih, status, N_HARI)
    asli_p = buat_panel(df, jual.sum(1), hilang, N_HARI)
    x, y, hasil, _ = bandingkan(
        {MENTAH: (mentah_p, mentah_p.permintaan), "LightGBM, dipulihkan": (pulih_p, pulih_p.permintaan),
         UTAMA: (pulih_p, acak.reshape(-1, N_HARI)), ASLI: (asli_p, asli_p.permintaan)},
        mentah_p, asli_p.permintaan, asli_p.habis == 0, 300_000, rng)
    jam = np.rint(16 * ambil(tutup.mean(1).reshape(-1, N_HARI), x)).astype(int)
    toko = asli_p.statis["store_id"].to_numpy()[x["deret"]]

    cakupan, selisih = [], []
    for kel, (lo, hi) in KELOMPOK.items():
        k = (jam >= lo) & (jam <= hi)
        cakupan += [{"kelompok": kel, "porsi_hari_%": 100 * k.mean(), "rata_permintaan": y[k].mean(), "metode": n,
                     "cakupan_q50": 100 * (y[k] <= hasil[n][k, 0] + 1e-9).mean()} for n in (ASLI, UTAMA, MENTAH)]
    for hari, k in (("Hanya hari stok lengkap", jam == 0), ("Semua hari", jam >= 0)):
        nilai = {n: v[k] for n, v in hasil.items()}
        selisih += [{"pemulihan_dilatih": cara, "hari_dinilai": hari, "jumlah_hari": int(k.sum()),
                     **hemat(y[k], nilai, toko[k], a, m, rng)}
                    for m, a in ((UTAMA, MENTAH), (ASLI, MENTAH), (UTAMA, "Kuantil 28 hari"))]
    pd.DataFrame(cakupan).to_csv(OLAHAN / f"simulasi_{cara}_cakupan.csv", index=False)
    pd.DataFrame(selisih).to_csv(OLAHAN / f"simulasi_{cara}_biaya.csv", index=False)


def kestabilan():
    """Keunggulan model utama pada hari nyata di tiap masa."""
    sumber = {"Validasi, 12-25 Jun": TABEL / "11_hemat_validasi_nyata.csv",
              "Gladi bersih, 12-18 Jun": OLAHAN / "latihan_nyata_hemat.csv",
              "Uji akhir, 26 Jun-2 Jul": TABEL / "16_akhir_nyata_hemat.csv"}
    t = pd.concat([pd.read_csv(f).assign(masa=m) for m, f in sumber.items()])
    return t[t["acuan"].isin(["Kuantil 28 hari", MENTAH])][["masa", "acuan", "hemat_%", "bawah", "atas"]]


def pembanding_tambahan():
    """Aturan sederhana lain pada uji akhir, dihitung setelah data uji dibuka."""
    d = np.load(OLAHAN / "uji_akhir.npz")
    catat, pulih = d["mentah"].astype(float), d["pulih"].astype(float)
    y, lengkap = catat[:, N_HARI:], d["habis"][:, N_HARI:] == 0
    lalu = np.arange(N_HARI - 28, N_HARI)
    pekan = np.arange(N_HARI, y.shape[1] + N_HARI) % 7

    def kuantil(v, habis=None):
        v = v[:, lalu].copy()
        if habis is not None:  # deret dengan kurang dari 5 hari lengkap memakai semua hari
            buang = habis & ((~habis).sum(1) >= 5)[:, None]
            v[buang] = np.nan
        return np.repeat(np.nanquantile(v, KUANTIL, axis=1).T[:, None], len(pekan), 1)

    def berpola(v):  # satu pola hari dalam minggu untuk semua deret
        faktor = np.array([v[:, lalu[lalu % 7 == h]].mean() for h in range(7)])
        faktor /= faktor.mean()
        rata = np.quantile(v[:, lalu] / faktor[lalu % 7], KUANTIL, axis=1).T
        return rata[:, None] * faktor[pekan][None, :, None]

    metode = {
        "Kuantil 28 hari": d["acuan"],
        "Kuantil 28 hari, tanpa hari stok habis": kuantil(catat, d["habis"][:, lalu] > 0),
        "Kuantil 28 hari + pola mingguan": berpola(catat),
        "Kuantil 28 hari dari permintaan pulihan": kuantil(pulih),
        "Kuantil 28 hari dari permintaan pulihan + pola mingguan": berpola(pulih),
        UTAMA: d["prakiraan"]}
    nilai = {n: v[lengkap].astype(float) for n, v in metode.items()}
    toko = np.repeat(d["toko"][:, None], len(pekan), 1)[lengkap]
    rng = np.random.default_rng(SEED)
    return pd.DataFrame([hemat(y[lengkap], nilai, toko, a, UTAMA, rng) for a in nilai if a != UTAMA])


def per_hari():
    """Keunggulan tiap hari, supaya terlihat jika hasil bertumpu pada sedikit hari."""
    baris, sisa = [], []
    for masa, berkas, awal, tanggal in (("Gladi bersih", "latihan", N_HARI - 14, "2024-06-12"),
                                        ("Uji akhir", "uji_akhir", N_HARI, "2024-06-26")):
        d = np.load(OLAHAN / f"{berkas}.npz")
        y, lengkap = d["mentah"][:, awal:].astype(float), d["habis"][:, awal:] == 0
        metode = {UTAMA: d["prakiraan"], "Kuantil 28 hari": d["acuan"]}
        if masa == "Uji akhir":
            metode[MENTAH] = np.load(OLAHAN / "uji_akhir_mentah.npy")
        b = {n: sum((biaya(v[..., i].astype(float), y, q) * lengkap).sum(0) for i, q in enumerate(KUANTIL))
             for n, v in metode.items()}
        for acuan in list(metode)[1:]:
            selisih = b[acuan] - b[UTAMA]
            t = pd.DataFrame({"masa": masa, "acuan": acuan, "tanggal": pd.date_range(tanggal, periods=y.shape[1]),
                              "hemat_%": 100 * selisih / b[acuan], "andil_%": 100 * selisih / selisih.sum(),
                              "rata_penjualan": y.mean(0)})
            baris.append(t)
            puncak = int(np.argmax(selisih))
            lain = np.arange(len(t)) != puncak
            sisa.append({"masa": masa, "acuan": acuan, "hari_terbaik": t["tanggal"][puncak],
                         "hemat_%": 100 * selisih.sum() / b[acuan].sum(),
                         "hemat_tanpa_hari_terbaik_%": 100 * selisih[lain].sum() / b[acuan][lain].sum()})
    return pd.concat(baris), pd.DataFrame(sisa)


def tulis():
    biaya_sim = pd.concat([pd.read_csv(OLAHAN / f"simulasi_{c}_biaya.csv") for c in ("lengkap", "pola")])
    tabel = {"24_simulasi_cakupan": pd.read_csv(OLAHAN / "simulasi_lengkap_cakupan.csv"),
             "25_simulasi_biaya": biaya_sim, "26_kestabilan_antar_masa": kestabilan(),
             "27_pembanding_tambahan": pembanding_tambahan()}
    tabel["28_hemat_per_hari"], tabel["29_tanpa_hari_terbaik"] = per_hari()
    for n, t in tabel.items():
        t.round(3).to_csv(TABEL / f"{n}.csv", index=False)
        print(n, "\n", t.round(1).to_string(index=False), "\n")


if __name__ == "__main__":
    simulasi(sys.argv[2]) if sys.argv[1] == "simulasi" else tulis()
