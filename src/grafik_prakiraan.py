import numpy as np
import pandas as pd

from src.data import OLAHAN, TABEL
from src.gaya import BIRU, JINGGA, PUDAR, TINTA, TINTA2, angka, kanvas, simpan
from src.prakiraan import HORIZON, KUANTIL

AWAL = pd.Timestamp("2024-03-28")
UTAMA = "LightGBM, dipulihkan + ketidakpastian"
URUT = ["Minggu lalu", "Rata-rata 4 minggu", "Kuantil 28 hari", "Kuantil 28 hari, dipulihkan",
        "LightGBM, mentah", UTAMA]


def pilih_contoh(d, asal):
    """Deret cukup laku dan sering habis, dengan galat paling dekat ke median kelompoknya."""
    t = slice(asal + 1, asal + 1 + HORIZON)
    asli, tengah = d["mentah"][:, t], d["prakiraan"][:, :, 0]
    porsi = (d["habis"][:, asal - 27:asal + 1] > 0).mean(1)
    calon = np.flatnonzero((d["habis"][:, t] == 0).all(1) & (asli.mean(1) > 3)
                           & (porsi > 0.4) & (porsi < 0.7))
    galat = np.abs(asli[calon] - tengah[calon]).sum(1) / asli[calon].sum(1)
    return calon[np.argmin(np.abs(galat - np.median(galat)))]


def grafik_contoh(asal=75):
    d = np.load(OLAHAN / "validasi_nyata.npz")
    i = pilih_contoh(d, asal)
    tgl = pd.date_range(AWAL, periods=90)
    lalu, depan = np.arange(asal - 27, asal + 1), np.arange(asal + 1, asal + 1 + HORIZON)
    f = d["prakiraan"][i]
    fig, ax = kanvas("Contoh prakiraan 7 hari untuk satu produk di satu toko",
                     f"Toko {d['toko'][i]}, produk {d['produk'][i]}, dibuat dengan data s.d. 11 Jun 2024")
    ax.plot(tgl[lalu], d["pulih"][i, lalu], color=JINGGA, lw=2, label="Permintaan yang dipulihkan")
    ax.plot(tgl[lalu], d["mentah"][i, lalu], color="#8b8f96", lw=2, label="Penjualan tercatat")
    ax.fill_between(tgl[depan], f[:, 0], f[:, -1], color=BIRU, alpha=0.18, lw=0,
                    label="Rentang kuantil 50-90%")
    ax.plot(tgl[depan], f[:, 0], color=BIRU, lw=2, label="Prakiraan tengah")
    ax.plot(tgl[depan], d["mentah"][i, depan], "o", color=TINTA, ms=8, mec="white", mew=2,
            label="Penjualan sebenarnya (stok lengkap)")
    ax.axvline(tgl[asal] + pd.Timedelta(hours=12), color=TINTA2, lw=1.2, ls=(0, (6, 4)))
    ax.set_ylim(0, max(f.max(), d["pulih"][i, lalu].max(), d["mentah"][i, depan].max()) * 1.12)
    ax.set_ylabel("Unit indeks per hari")
    hari = tgl[lalu[0]:depan[-1] + 1:5]
    ax.set_xticks(hari, [f"{h.day} {'Mei' if h.month == 5 else 'Jun'}" for h in hari])
    ax.grid(axis="y")
    fig.subplots_adjust(top=0.74)
    ax.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(-0.02, 1.0),
              labelcolor=TINTA2, fontsize=9.5)
    simpan(fig, "04_contoh_prakiraan")
    return pd.DataFrame({"tanggal": tgl[depan], "sebenarnya": d["mentah"][i, depan],
                         **{f"q{int(q * 100)}": f[:, k] for k, q in enumerate(KUANTIL)}})


def grafik_biaya():
    nyata = pd.read_csv(TABEL / "10_validasi_nyata.csv").set_index("metode")["biaya_rata"]
    buatan = pd.read_csv(TABEL / "12_validasi_buatan.csv").set_index("metode")["biaya_rata"]
    fig, ax = kanvas("Model utama menekan biaya stok di kedua uji",
                     "Biaya kurang dan lebih stok, % dari permintaan, rata-rata lima tingkat aman",
                     (9, 6.2))
    y = np.arange(len(URUT))[::-1]
    for geser, warna, nama, t in ((0.19, BIRU, "Hari nyata dengan stok lengkap", nyata),
                                  (-0.19, PUDAR, "Stok habis buatan", buatan)):
        ax.barh(y + geser, t[URUT], height=0.34, color=warna, label=nama)
        for yy, v in zip(y + geser, t[URUT]):
            ax.text(v + 0.3, yy, angka(v), va="center")
    nama_y = [u.replace("LightGBM, dipulihkan + ketidakpastian", "Model utama\n(LightGBM, dipulihkan)")
              .replace("Kuantil 28 hari, dipulihkan", "Kuantil 28 hari,\ndipulihkan") for u in URUT]
    ax.set(yticks=y, yticklabels=nama_y, xlabel="Biaya relatif (makin kecil makin baik)",
           xlim=(0, max(nyata.max(), buatan.max()) * 1.12))
    ax.grid(axis="x")
    fig.subplots_adjust(left=0.23, top=0.79, bottom=0.15)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=TINTA2)
    simpan(fig, "05_biaya_validasi", "Validasi 12-25 Jun 2024.")


def grafik_cakupan():
    t = pd.read_csv(TABEL / "12_validasi_buatan.csv").set_index("metode")
    target = [100 * q for q in KUANTIL]
    ambil = lambda m: [t.loc[m, f"cakupan_q{int(q)}"] for q in target]
    fig, ax = kanvas("Tanpa pemulihan, stok jauh lebih sering kurang dari rencana",
                     "Persentase hari yang permintaannya tercukupi, uji stok habis buatan")
    ax.plot(target, target, color=TINTA2, lw=1.5, ls=(0, (6, 4)))
    ax.text(90.6, 92, "Sasaran 90%", va="center", color=TINTA2)
    for m, w, n in ((UTAMA, BIRU, "Model utama"), ("LightGBM, mentah", JINGGA, "Dari data\nmentah")):
        v = ambil(m)
        ax.plot(target, v, color=w, lw=2, marker="o", ms=8, mec="white", mew=2)
        ax.text(90.6, v[-1] - (1.5 if m == UTAMA else 0), f"{n}\n{angka(v[-1])}%", va="center")
    ax.set(xticks=target, xticklabels=[f"{int(q)}%" for q in target], xlim=(48.5, 97), ylim=(30, 95),
           xlabel="Tingkat aman yang direncanakan", ylabel="Hari tercukupi (%)")
    ax.grid(axis="y")
    simpan(fig, "06_cakupan_buatan", "Validasi 12-25 Jun 2024.")


if __name__ == "__main__":
    print(grafik_contoh().round(2))
    grafik_biaya()
    grafik_cakupan()
