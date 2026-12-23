"""Data demo dari uji akhir yang terkunci.

python -m src.siapkan_demo rekam nyata|buatan   (putar ulang uji akhir, simpan prakiraannya)
python -m src.siapkan_demo tulis                (buat demo/data.js)
python -m src.siapkan_demo versi                (perbarui penanda versi berkas di index.html)
"""
import hashlib
import json
import re
import sys

import numpy as np
import pandas as pd

from src import uji_akhir
from src.data import AKAR, OLAHAN, SEED, TABEL
from src.keputusan import saran_stok
from src.prakiraan import HORIZON, KUANTIL
from src.telaah_lanjutan import ASLI, MENTAH
from src.uji_akhir import UTAMA
from src.uji_pemulihan import N_HARI

METODE = {"utama": UTAMA, "mentah": MENTAH, "acuan": "Kuantil 28 hari"}
KISI = np.round(np.arange(0.5, 0.901, 0.01), 2)
N_LAPIS, PER_LAPIS, RIWAYAT = 5, 40, 28


def rekam(dunia):
    """Jalankan uji akhir apa adanya sambil menyimpan kurang/lebih stok per tingkat aman."""
    lama = {f.name: f.read_bytes() for f in TABEL.glob(f"*_akhir_{dunia}_*.csv")}
    ringkas_asli, model_asli, semua = uji_akhir.rangkum, uji_akhir.ModelKuantil, []

    def ringkas(y, nilai):
        baris = [{"metode": k, "q": q, "kurang": np.maximum(y - s, 0).sum() / y.sum(),
                  "lebih": np.maximum(s - y, 0).sum() / y.sum()}
                 for k, n in METODE.items() for q in KISI for s in [saran_stok(nilai[n], q)]]
        pd.DataFrame(baris).to_csv(OLAHAN / f"kurva_{dunia}.csv", index=False)
        return ringkas_asli(y, nilai)

    class Perekam(model_asli):
        def prakirakan(self, x):
            semua.append(super().prakirakan(x))
            return semua[-1]

    uji_akhir.rangkum, uji_akhir.ModelKuantil = ringkas, Perekam
    uji_akhir.jalankan("akhir", dunia)
    if dunia == "nyata":  # model pertama yang dilatih adalah model mentah
        v = semua[0].reshape(HORIZON, -1, len(KUANTIL)).transpose(1, 0, 2)
        np.save(OLAHAN / "uji_akhir_mentah.npy", v.astype("float32"))
    beda = [n for n, isi in lama.items() if (TABEL / n).read_bytes() != isi]
    print(f"{dunia}: {len(lama)} tabel diulang, berubah: {beda or 'tidak ada'}")


def pilih_deret(volume, rng):
    """Acak berlapis menurut volume penjualan, tanpa melihat hasil model."""
    lapis = np.array_split(np.argsort(volume, kind="stable"), N_LAPIS)
    return [(k, int(i)) for k, l in enumerate(lapis) for i in np.sort(rng.choice(l, PER_LAPIS, replace=False))]


def tulis():
    d = dict(np.load(OLAHAN / "uji_akhir.npz"))
    kuantil = {"utama": d["prakiraan"], "mentah": np.load(OLAHAN / "uji_akhir_mentah.npy"), "acuan": d["acuan"]}
    lalu, uji = slice(N_HARI - RIWAYAT, N_HARI), slice(N_HARI, N_HARI + HORIZON)
    b = lambda x, n=2: np.round(np.asarray(x, dtype=float), n).tolist()
    deret = [{"toko": int(d["toko"][i]), "produk": int(d["produk"][i]), "lapis": k,
              "catat": b(d["mentah"][i, lalu]), "pulih": b(d["pulih"][i, lalu]),
              "uji": b(d["mentah"][i, uji]), "habis": np.rint(d["habis"][i, uji] * 16).astype(int).tolist(),
              **{m: b(v[i], 3) for m, v in kuantil.items()}}
             for k, i in pilih_deret(d["mentah"][:, :N_HARI].mean(1), np.random.default_rng(SEED))]
    kurva = {}
    for dunia in ("nyata", "buatan"):
        t = pd.read_csv(OLAHAN / f"kurva_{dunia}.csv")
        kurva[dunia] = {m: {k: b(g[k], 5) for k in ("kurang", "lebih")} for m, g in t.groupby("metode")}
    sim = pd.read_csv(TABEL / "25_simulasi_biaya.csv").query("pemulihan_dilatih == 'lengkap'")
    sim = sim[sim["acuan"] == MENTAH].set_index(["hari_dinilai", "metode"])["hemat_%"]
    simulasi = {k: {"utama": b(sim[hari, UTAMA]), "asli": b(sim[hari, ASLI])}
                for k, hari in (("lengkap", "Hanya hari stok lengkap"), ("semua", "Semua hari"))}
    masa = pd.read_csv(TABEL / "26_kestabilan_antar_masa.csv")
    masa = b(masa[masa["acuan"] == MENTAH]["hemat_%"])  # validasi, gladi bersih, uji akhir
    h = pd.read_csv(TABEL / "28_hemat_per_hari.csv").query("masa == 'Uji akhir' and acuan == 'Kuantil 28 hari'")
    s = pd.read_csv(TABEL / "29_tanpa_hari_terbaik.csv").query("masa == 'Uji akhir' and acuan == 'Kuantil 28 hari'")
    puncak = {"andil": b(h["andil_%"].max()), "tanpa": b(s["hemat_tanpa_hari_terbaik_%"].iloc[0])}
    dinilai = {d: b(pd.read_csv(TABEL / f"{n}_akhir_{d}_info.csv")["hari_dinilai_%"].iloc[0], 1)
               for d, n in (("nyata", 18), ("buatan", 22))}
    hemat = {}
    for dunia, nomor in (("nyata", 16), ("buatan", 20)):
        t = pd.read_csv(TABEL / f"{nomor}_akhir_{dunia}_hemat.csv").set_index("acuan")
        hemat[dunia] = {m: b(t.loc[METODE[m], ["hemat_%", "bawah", "atas"]]) for m in ("acuan", "mentah")}
    isi = {"mulai": "2024-05-29", "awal_uji": "2024-06-26", "kuantil": KUANTIL, "kisi": KISI.tolist(),
           "deret": deret, "kurva": kurva, "hemat": hemat, "simulasi": simulasi,
           "masa": masa, "puncak": puncak, "dinilai": dinilai}
    tujuan = AKAR / "demo" / "data.js"
    tujuan.parent.mkdir(exist_ok=True)
    tujuan.write_text("window.STOK = " + json.dumps(isi, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(len(deret), "deret,", round(tujuan.stat().st_size / 1024), "KB")
    versi()


def halaman_berversi():
    """index.html dengan sidik isi tiap berkas, supaya peramban tidak memakai salinan lama."""
    def tandai(m):
        isi = (AKAR / "demo" / m[1]).read_text(encoding="utf-8")
        return f'"{m[1]}?v={hashlib.sha256(isi.encode()).hexdigest()[:8]}"'
    teks = (AKAR / "demo" / "index.html").read_text(encoding="utf-8")
    return re.sub(r'"(style\.css|data\.js|app\.js)(?:\?v=\w+)?"', tandai, teks)


def versi():
    (AKAR / "demo" / "index.html").write_text(halaman_berversi(), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    rekam(sys.argv[2]) if sys.argv[1] == "rekam" else {"tulis": tulis, "versi": versi}[sys.argv[1]]()
