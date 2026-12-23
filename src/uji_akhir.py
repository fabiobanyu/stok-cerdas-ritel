"""Uji akhir 26 Jun-2 Jul 2024. Mode `latihan` memakai 12-18 Jun dan tidak membuka data uji.

python -m src.uji_akhir latihan|akhir nyata|buatan
python -m src.uji_akhir kunci
"""
import hashlib
import json
import sys

import numpy as np
import pandas as pd

from src.data import AKAR, AKHIR_LATIH, AKHIR_VALIDASI, KUNCI, OLAHAN, SEED, TABEL
from src.keputusan import ringkas_stok, saran_stok, tingkat_aman
from src.prakiraan import (
    HORIZON, KUANTIL, ModelKuantil, Panel, ambil, aturan_sederhana, buat_fitur, buat_panel, susun_latih,
)
from src.uji_pemulihan import N_HARI
from src.uji_prakiraan import (
    ASAL_LATIH, JENDELA, KUAT, PRODUK_KHUSUS, UTAMA, dunia_buatan, hemat, muat_bersih,
    pulihkan_riwayat, rangkum,
)

BERKAS_KUNCI = AKAR / "docs" / "kunci_model.json"
KODE = ("data", "pemulihan", "uji_pemulihan", "prakiraan", "uji_prakiraan", "keputusan", "uji_akhir")
ACUAN = ("Kuantil 28 hari", "Rata-rata 4 minggu", "Minggu lalu", "LightGBM, mentah")
BIAYA = ((1000, 1000), (3000, 1000), (9000, 1000))  # skenario rupiah per unit: kurang, terbuang
N_CONTOH = {"nyata": (400_000, 400_000), "buatan": (300_000, 200_000)}  # prakiraan, pemulihan


def sidik():
    return {n: hashlib.sha256((AKAR / "src" / f"{n}.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for n in KODE}


def kunci():
    if BERKAS_KUNCI.exists():
        raise SystemExit("model sudah dikunci")
    isi = {
        "dikunci": pd.Timestamp.now().isoformat(timespec="seconds"),
        "model": UTAMA, "seed": SEED, "kuantil": KUANTIL, "param": ModelKuantil().param,
        "pemulihan": {"jendela": JENDELA, "kuat": KUAT}, "produk_dikeluarkan": PRODUK_KHUSUS,
        "data_latih": "28 Mar s.d. 25 Jun 2024", "data_uji": "26 Jun s.d. 2 Jul 2024",
        "ukuran_utama": "persen penurunan biaya rata-rata lima kuantil terhadap Kuantil 28 hari, "
                        "uji nyata, hari dengan stok lengkap, selang 95% bootstrap per toko",
        "berhasil_jika": "batas bawah selang di atas 0",
        "ukuran_pendamping": [f"terhadap {a}" for a in ACUAN[1:]] + ["uji stok habis buatan", "cakupan kuantil"],
        "catatan_sebelum_dibuka": "Terhadap LightGBM mentah pada hari nyata, model utama unggul 1,7% di "
                                  "validasi dua minggu tetapi kalah 3,4% pada gladi bersih 12-18 Jun. "
                                  "Arah perbandingan ini belum pasti. Hari dengan stok lengkap cenderung lebih sepi.",
        "sha256": sidik()}
    BERKAS_KUNCI.write_text(json.dumps(isi, indent=2, ensure_ascii=False), encoding="utf-8")


def periksa_kunci():
    if not BERKAS_KUNCI.exists():
        raise SystemExit("kunci model dulu: python -m src.uji_akhir kunci")
    lama = json.loads(BERKAS_KUNCI.read_text(encoding="utf-8"))["sha256"]
    beda = [n for n, s in sidik().items() if lama[n] != s]
    if beda:
        raise SystemExit(f"kode berubah setelah dikunci: {beda}")


def potong_panel(p, awal, akhir):
    s = slice(awal, akhir)
    return Panel(p.permintaan[:, s], p.habis[:, s], p.diskon[:, s], p.aktivitas[:, s],
                 p.libur[:, s], p.hari[s], p.statis)


def sambung_panel(a, b):
    pd.testing.assert_frame_equal(a.statis, b.statis)
    return Panel(*[np.hstack([getattr(a, k), getattr(b, k)])
                   for k in ("permintaan", "habis", "diskon", "aktivitas", "libur", "hari")], a.statis)


def panel_uji(df):
    """Panel 7 hari dari data uji untuk deret yang sama dengan `df`."""
    du, ju, hu = muat_bersih("eval")
    pakai = pd.MultiIndex.from_frame(du[KUNCI]).isin(pd.MultiIndex.from_frame(df[KUNCI].drop_duplicates()))
    return buat_panel(du[pakai].reset_index(drop=True), ju[pakai].sum(1), hu[pakai], HORIZON)


def jalankan(mode, dunia):
    if mode == "akhir":
        periksa_kunci()
        akhir, n_lalu = AKHIR_VALIDASI, N_HARI
    else:
        akhir, n_lalu = AKHIR_LATIH, N_HARI - 14
    rng = np.random.default_rng(SEED)
    n_prakiraan, n_pulih = N_CONTOH[dunia]
    if dunia == "nyata":
        df, jual, hilang = muat_bersih()
        tampak, status = jual, hilang
    else:
        df, jual, hilang, tutup, _ = dunia_buatan(rng)
        tampak, status = jual * ~tutup, hilang | tutup
    pulih, acak = pulihkan_riwayat(df, tampak, status, akhir, rng, n_pulih)
    penuh = [buat_panel(df, v, status, N_HARI) for v in (tampak.sum(1), pulih)]
    masa_uji = (panel_uji(df) if mode == "akhir"
                else potong_panel(buat_panel(df, jual.sum(1), hilang, N_HARI), n_lalu, n_lalu + HORIZON))
    mentah_p, pulih_p = (sambung_panel(potong_panel(p, 0, n_lalu), masa_uji) for p in penuh)
    del jual, tampak, hilang, status, df, penuh

    asal = n_lalu - 1
    geser = asal - (N_HARI - 15)
    hasil = aturan_sederhana(mentah_p, asal)
    for nama, p, sasaran in (("LightGBM, mentah", mentah_p, mentah_p.permintaan),
                             (UTAMA, pulih_p, acak.reshape(-1, N_HARI))):
        x = susun_latih(p, [a + geser for a in ASAL_LATIH], rng, n_prakiraan)
        if x["indeks_hari"].max() > asal:
            raise RuntimeError("sasaran latih melewati tanggal prakiraan")
        hasil[nama] = ModelKuantil().latih(x, ambil(sasaran, x)).prakirakan(buat_fitur(p, asal))

    x = buat_fitur(mentah_p, asal)[["deret", "indeks_hari", "horizon"]]
    pakai = ambil(mentah_p.habis, x) == 0
    y = ambil(mentah_p.permintaan, x)[pakai]
    nilai = {n: v[pakai] for n, v in hasil.items()}
    toko = mentah_p.statis["store_id"].to_numpy()[x["deret"][pakai]]
    biaya_rp = []
    for cu, co in BIAYA:
        q = tingkat_aman(cu, co)
        for n, v in nilai.items():
            biaya_rp.append({"rugi_kurang": cu, "rugi_terbuang": co, "tingkat_aman": q, "metode": n,
                             **ringkas_stok(saran_stok(v, q), y, cu, co)})
    tabel = {"hasil": rangkum(y, nilai),
             "hemat": pd.DataFrame([hemat(y, nilai, toko, a, UTAMA, rng) for a in ACUAN]),
             "stok": pd.DataFrame(biaya_rp),
             "info": pd.DataFrame([{"deret": len(mentah_p.permintaan), "hari_dinilai": int(pakai.sum()),
                                    "hari_dinilai_%": 100 * pakai.mean()}])}
    tujuan = TABEL if mode == "akhir" else OLAHAN
    nomor = {"nyata": 15, "buatan": 19}[dunia]
    for i, (n, t) in enumerate(tabel.items()):
        awal = f"{nomor + i}_akhir" if mode == "akhir" else "latihan"
        t.round(4).to_csv(tujuan / f"{awal}_{dunia}_{n}.csv", index=False)
    if dunia == "nyata":
        bentuk = {n: v.reshape(HORIZON, -1, len(KUANTIL)).transpose(1, 0, 2).astype("float32")
                  for n, v in hasil.items() if n in (UTAMA, "Kuantil 28 hari")}
        np.savez_compressed(
            OLAHAN / f"{'uji_akhir' if mode == 'akhir' else 'latihan'}.npz",
            prakiraan=bentuk[UTAMA], acuan=bentuk["Kuantil 28 hari"],
            mentah=mentah_p.permintaan.astype("float32"), pulih=pulih_p.permintaan.astype("float32"),
            habis=mentah_p.habis.astype("float32"),
            toko=mentah_p.statis["store_id"], produk=mentah_p.statis["product_id"])
    return tabel


if __name__ == "__main__":
    if sys.argv[1] == "kunci":
        kunci()
    else:
        for n, t in jalankan(*sys.argv[1:3]).items():
            print(n, "\n", t.round(2).to_string(index=False), "\n")
