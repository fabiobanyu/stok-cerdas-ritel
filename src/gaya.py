import matplotlib
import matplotlib.pyplot as plt

from src.data import GAMBAR

BIRU, JINGGA, HIJAU = "#257de0", "#f47230", "#00b894"
PUDAR, TINTA, TINTA2, GARIS = "#c9ccd1", "#191919", "#666666", "#e6e6e6"
SUMBER = "Sumber: FreshRetailNet-50K (Dingdong-Inc, CC BY 4.0), diolah."

matplotlib.rcParams.update({
    "font.family": "Segoe UI", "font.size": 11, "text.color": TINTA,
    "axes.edgecolor": GARIS, "axes.labelcolor": TINTA2, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "xtick.color": TINTA2, "ytick.color": TINTA2, "ytick.left": False, "xtick.bottom": False,
    "grid.color": GARIS, "grid.linewidth": 0.8, "savefig.dpi": 200,
})


def kanvas(judul, subjudul, ukuran=(9, 5.2)):
    fig, ax = plt.subplots(figsize=ukuran)
    fig.subplots_adjust(top=0.80, bottom=0.17, left=0.09, right=0.96)
    fig.text(0.03, 0.94, judul, fontsize=15, fontweight="bold", va="center")
    fig.text(0.03, 0.875, subjudul, fontsize=10.5, color=TINTA2, va="center")
    return fig, ax


def simpan(fig, nama, catatan=""):
    fig.text(0.03, 0.03, f"{SUMBER} {catatan}".strip(), fontsize=8.5, color=TINTA2)
    GAMBAR.mkdir(parents=True, exist_ok=True)
    fig.savefig(GAMBAR / f"{nama}.png")
    plt.close(fig)


def angka(x, d=1):
    return f"{x:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")
