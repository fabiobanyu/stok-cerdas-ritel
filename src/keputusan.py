import numpy as np

from src.prakiraan import KUANTIL


def tingkat_aman(cu, co):
    """q = Cu / (Cu + Co). Cu: rugi per unit kurang, Co: rugi per unit terbuang."""
    if cu < 0 or co < 0:
        raise ValueError("biaya tidak boleh negatif")
    return 0.5 if cu + co == 0 else cu / (cu + co)


def saran_stok(prakiraan, q, kuantil=KUANTIL):
    """Stok pada tingkat aman q, diinterpolasi antarkuantil dan dibatasi ke rentang model."""
    prakiraan = np.asarray(prakiraan, dtype=float)
    q = float(np.clip(q, kuantil[0], kuantil[-1]))
    i = min(int(np.searchsorted(kuantil, q, side="right")) - 1, len(kuantil) - 2)
    bobot = (q - kuantil[i]) / (kuantil[i + 1] - kuantil[i])
    return (1 - bobot) * prakiraan[..., i] + bobot * prakiraan[..., i + 1]


def biaya_stok(stok, permintaan, cu, co):
    stok, permintaan = np.asarray(stok, dtype=float), np.asarray(permintaan, dtype=float)
    return cu * np.maximum(permintaan - stok, 0) + co * np.maximum(stok - permintaan, 0)


def ringkas_stok(stok, permintaan, cu, co):
    total = permintaan.sum()
    return {"biaya_per_unit": biaya_stok(stok, permintaan, cu, co).sum() / total,
            "terlayani_%": 100 * np.minimum(stok, permintaan).sum() / total,
            "sisa_%": 100 * np.maximum(stok - permintaan, 0).sum() / total,
            "hari_cukup_%": 100 * (stok + 1e-9 >= permintaan).mean()}
