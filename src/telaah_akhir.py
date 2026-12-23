"""Batas atas cakupan pada data uji. Dibuat setelah uji akhir, tidak dipakai mengubah model.

Pada hari stok habis, permintaan >= penjualan tercatat. Jadi porsi hari dengan
penjualan tercatat <= stok saran adalah batas atas cakupan yang sebenarnya.
Sasaran kuantil hanya berlaku untuk baris "Semua hari", tidak untuk tiap kelompok.
Jalankan dulu: python -m src.siapkan_demo rekam nyata
"""
import numpy as np
import pandas as pd

from src.data import OLAHAN, TABEL
from src.prakiraan import KUANTIL
from src.uji_akhir import UTAMA
from src.uji_pemulihan import N_HARI

KELOMPOK = {"Stok lengkap": (0, 0), "Habis 1-2 jam": (1, 2), "Habis 3-15 jam": (3, 15),
            "Semua hari": (0, 16)}


def jalankan():
    d = np.load(OLAHAN / "uji_akhir.npz")
    catat = d["mentah"][:, N_HARI:].astype(float)
    jam = np.rint(d["habis"][:, N_HARI:] * 16).astype(int)
    model = {"Kuantil 28 hari": d["acuan"], "LightGBM, mentah": np.load(OLAHAN / "uji_akhir_mentah.npy"), UTAMA: d["prakiraan"]}
    baris = []
    for kel, (lo, hi) in KELOMPOK.items():
        m = (jam >= lo) & (jam <= hi)
        for nama, v in model.items():
            b = {"kelompok": kel, "porsi_hari_%": 100 * m.mean(), "rata_tercatat": catat[m].mean(), "metode": nama}
            for i, q in enumerate(KUANTIL):
                b[f"cakupan_maks_q{int(q * 100)}"] = 100 * (catat[m] <= v[..., i][m] + 1e-6).mean()
            b["stok_q50_vs_tercatat_%"] = 100 * (v[..., 0][m].sum() / catat[m].sum() - 1)
            baris.append(b)
    t = pd.DataFrame(baris)
    t.round(3).to_csv(TABEL / "23_telaah_cakupan_maksimum.csv", index=False)
    return t


if __name__ == "__main__":
    print(jalankan().round(1).to_string(index=False))
