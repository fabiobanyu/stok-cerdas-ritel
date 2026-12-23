import numpy as np
import pandas as pd

from src.data import TABEL
from src.gaya import BIRU, HIJAU, JINGGA, PUDAR, TINTA, TINTA2, angka, kanvas, simpan
from src.telaah_lanjutan import ASLI, MENTAH
from src.uji_akhir import ACUAN, UTAMA

CATATAN = "Uji akhir 26 Jun-2 Jul 2024."
SIMULASI = "Validasi 12-25 Jun 2024, stok 12.000 deret dibatasi buatan."
NAMA = {UTAMA: "Model utama", MENTAH: "Model mentah", "Kuantil 28 hari": "Kuantil 28 hari",
        ASLI: "Belajar dari permintaan asli"}
WARNA = {UTAMA: BIRU, MENTAH: JINGGA, "Kuantil 28 hari": "#8b8f96", ASLI: HIJAU}


def grafik_hemat():
    urut = [a for a in ACUAN[::-1] if a != "LightGBM, mentah"] + ["LightGBM, mentah"]
    fig, ax = kanvas("Unggul dari aturan sederhana, belum pasti dari model mentah",
                     "Penurunan biaya stok oleh model utama terhadap tiap pembanding, garis = selang 95%",
                     (9, 5.6))
    y = np.arange(len(urut))[::-1]
    for geser, warna, nama, berkas in ((0.19, BIRU, "Hari nyata dengan stok lengkap", "16_akhir_nyata_hemat"),
                                       (-0.19, PUDAR, "Stok habis buatan", "20_akhir_buatan_hemat")):
        t = pd.read_csv(TABEL / f"{berkas}.csv").set_index("acuan").loc[urut]
        v = t["hemat_%"].to_numpy()
        ax.barh(y + geser, v, height=0.34, color=warna, label=nama)
        ax.errorbar(v, y + geser, xerr=[v - t["bawah"], t["atas"] - v], fmt="none", ecolor=TINTA, lw=1.2)
        for yy, x, lo, hi in zip(y + geser, v, t["bawah"], t["atas"]):
            ax.text(hi + 0.8 if x > 0 else lo - 0.8, yy, f"{angka(x)}%", va="center",
                    ha="left" if x > 0 else "right")
    ax.axvline(0, color=TINTA2, lw=1)
    label = [a.replace("LightGBM, mentah", "Model mentah\n(tanpa pemulihan)") for a in urut]
    ax.set(yticks=y, yticklabels=label, xlabel="Penurunan biaya (%), negatif berarti model utama lebih mahal",
           xlim=(-17, 54))
    ax.grid(axis="x")
    fig.subplots_adjust(left=0.21, top=0.78, bottom=0.17)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=TINTA2)
    simpan(fig, "07_hasil_uji_akhir", CATATAN)


def grafik_cakupan_simulasi():
    t = pd.read_csv(TABEL / "24_simulasi_cakupan.csv")
    kel = list(t["kelompok"].unique())
    porsi = t.groupby("kelompok")["porsi_hari_%"].first()
    fig, ax = kanvas("Sasaran 50% berlaku untuk semua hari, bukan tiap kelompok hari",
                     "Hari yang permintaan aslinya tidak melebihi prakiraan tengah, pada simulasi", (9, 5.6))
    x = np.arange(len(kel))
    for geser, m in ((-0.27, ASLI), (0, UTAMA), (0.27, MENTAH)):
        v = t[t["metode"] == m].set_index("kelompok").loc[kel, "cakupan_q50"]
        ax.bar(x + geser, v, width=0.25, color=WARNA[m], label=NAMA[m])
        for xx, vv in zip(x + geser, v):
            ax.text(xx, vv + 1.6, angka(vv), ha="center", zorder=5,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.2))
    ax.axhline(50, color=TINTA2, lw=1.4, ls=(0, (6, 4)))
    ax.set(xticks=x, ylabel="Porsi hari (%)", ylim=(0, 84),
           xticklabels=[f"{k}\n({angka(porsi[k], 0)}% hari)" for k in kel])
    ax.grid(axis="y")
    fig.subplots_adjust(top=0.78, bottom=0.2)
    ax.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=TINTA2)
    simpan(fig, "08_simulasi_cakupan", SIMULASI)


def grafik_biaya_simulasi():
    t = pd.read_csv(TABEL / "25_simulasi_biaya.csv")
    t = t[(t["pemulihan_dilatih"] == "lengkap") & (t["acuan"] == MENTAH)]
    hari = ["Hanya hari stok lengkap", "Semua hari"]
    fig, ax = kanvas("Menilai hari stok lengkap saja membalik pemenangnya",
                     "Penurunan biaya terhadap model mentah pada simulasi, garis = selang 95%")
    y = np.arange(len(hari))[::-1]
    for geser, m in ((0.19, UTAMA), (-0.19, ASLI)):
        g = t[t["metode"] == m].set_index("hari_dinilai").loc[hari]
        v = g["hemat_%"].to_numpy()
        ax.barh(y + geser, v, height=0.34, color=WARNA[m], label=NAMA[m])
        ax.errorbar(v, y + geser, xerr=[v - g["bawah"], g["atas"] - v], fmt="none", ecolor=TINTA, lw=1.2)
        for yy, x, lo, hi in zip(y + geser, v, g["bawah"], g["atas"]):
            ax.text(hi + 0.6 if x > 0 else lo - 0.6, yy, f"{angka(x)}%", va="center", ha="left" if x > 0 else "right")
    ax.axvline(0, color=TINTA2, lw=1)
    ax.set(yticks=y, yticklabels=["Hanya hari\nstok lengkap", "Semua hari"], xlim=(-30, 24),
           xlabel="Penurunan biaya (%), negatif berarti lebih mahal daripada model mentah")
    ax.grid(axis="x")
    fig.subplots_adjust(left=0.16, top=0.77)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=TINTA2)
    simpan(fig, "10_simulasi_biaya", SIMULASI)


def grafik_per_hari():
    t = pd.read_csv(TABEL / "28_hemat_per_hari.csv")
    t = t[t["acuan"] == "Kuantil 28 hari"]
    fig, ax = kanvas("Satu hari Minggu menyumbang lebih dari separuh penghematan",
                     "Penurunan biaya model utama terhadap kuantil 28 hari, per hari", (9, 5.4))
    x = np.arange(7)
    for geser, warna, masa, nama in ((-0.2, PUDAR, "Gladi bersih", "Gladi bersih, 12-18 Jun"),
                                     (0.2, BIRU, "Uji akhir", "Uji akhir, 26 Jun-2 Jul")):
        v = t[t["masa"] == masa]["hemat_%"].to_numpy()
        ax.bar(x + geser, v, width=0.36, color=warna, label=nama)
        for xx, vv in zip(x + geser, v):
            ax.text(xx, max(vv, 0) + 0.8, angka(vv), ha="center")
    ax.axhline(0, color=TINTA2, lw=1)
    ax.set(xticks=x, xticklabels=["Rabu", "Kamis", "Jumat", "Sabtu", "Minggu", "Senin", "Selasa"],
           ylabel="Penurunan biaya (%)", ylim=(-3, 49))
    ax.grid(axis="y")
    fig.subplots_adjust(top=0.78)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-0.02, 1.0), labelcolor=TINTA2)
    simpan(fig, "11_hemat_per_hari", "Hari dengan stok lengkap.")


def grafik_pilihan_stok():
    t = pd.read_csv(TABEL / "17_akhir_nyata_stok.csv")
    fig, ax = kanvas("Kedua model hampir setara, bedanya seberapa banyak menyetok",
                     "Titik dari kiri ke kanan: tingkat aman 50%, 75%, 90%. Makin ke kiri atas makin baik.")
    letak = {UTAMA: (1.2, 0.7), "LightGBM, mentah": (-1.0, 1.6), "Kuantil 28 hari": (1.5, -1.2)}
    for m in letak:
        g = t[t["metode"] == m].sort_values("tingkat_aman")
        ax.plot(g["sisa_%"], g["terlayani_%"], color=WARNA[m], lw=2, marker="o", ms=8, mec="white", mew=2)
        i = {"LightGBM, mentah": 0}.get(m, 2 if m == UTAMA else 1)
        dx, dy = letak[m]
        kiri = m == "LightGBM, mentah"
        ax.text(g["sisa_%"].iloc[i] + dx, g["terlayani_%"].iloc[i] + dy, NAMA[m],
                ha="right" if kiri else "left", va="center")
    ax.set(xlabel="Sisa stok (% dari permintaan)", ylabel="Permintaan terlayani (%)",
           xlim=(0, 92), ylim=(70, 101.5))
    ax.grid(axis="both")
    simpan(fig, "09_terlayani_vs_sisa", f"{CATATAN} Hari dengan stok lengkap.")


if __name__ == "__main__":
    grafik_hemat()
    grafik_cakupan_simulasi()
    grafik_biaya_simulasi()
    grafik_per_hari()
    grafik_pilihan_stok()
