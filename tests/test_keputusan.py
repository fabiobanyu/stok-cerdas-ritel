import numpy as np
import pandas as pd
import pytest

from src.keputusan import biaya_stok, ringkas_stok, saran_stok, tingkat_aman
from src.prakiraan import Panel, biaya
from src.uji_akhir import potong_panel, sambung_panel

F = np.array([[5.0, 6.0, 7.0, 8.0, 10.0]])


def test_tingkat_aman():
    assert tingkat_aman(3000, 1000) == 0.75
    assert tingkat_aman(0, 0) == 0.5
    with pytest.raises(ValueError):
        tingkat_aman(-1, 1000)


def test_biaya_stok():
    assert biaya_stok(8, 10, 3000, 1000) == 6000
    assert biaya_stok(12, 10, 3000, 1000) == 2000


@pytest.mark.parametrize("q, stok", [(0.5, 5), (0.6, 6), (0.75, 7.5), (0.9, 10), (0.0, 5), (1.0, 10)])
def test_saran_stok(q, stok):
    assert saran_stok(F, q)[0] == pytest.approx(stok)


def test_saran_naik_bila_kehabisan_makin_mahal():
    s = [saran_stok(F, tingkat_aman(cu, 1000))[0] for cu in range(0, 20000, 500)]
    assert (np.diff(s) >= -1e-12).all()


def test_biaya_rupiah_sebanding_dengan_biaya_kuantil():
    stok, minta = np.array([8.0, 12.0, 3.0]), np.array([10.0, 10.0, 3.0])
    assert biaya_stok(stok, minta, 3000, 1000) == pytest.approx(4000 * biaya(stok, minta, 0.75))


def test_ringkas_stok():
    r = ringkas_stok(np.array([8.0, 12.0]), np.array([10.0, 10.0]), 3000, 1000)
    assert r == pytest.approx({"biaya_per_unit": 400, "terlayani_%": 90, "sisa_%": 10, "hari_cukup_%": 50})


def test_panel_dipotong_lalu_disambung_kembali_sama():
    rng = np.random.default_rng(0)
    p = Panel(*[rng.random((4, 20)) for _ in range(5)], np.arange(20) % 7, pd.DataFrame({"store_id": range(4)}))
    q = sambung_panel(potong_panel(p, 0, 13), potong_panel(p, 13, 20))
    for k in ("permintaan", "habis", "diskon", "aktivitas", "libur", "hari"):
        assert (getattr(p, k) == getattr(q, k)).all()


def test_sambung_menolak_deret_berbeda():
    a = Panel(*[np.zeros((2, 3))] * 5, np.arange(3), pd.DataFrame({"store_id": [1, 2]}))
    b = Panel(*[np.zeros((2, 3))] * 5, np.arange(3), pd.DataFrame({"store_id": [2, 1]}))
    with pytest.raises(AssertionError):
        sambung_panel(a, b)
