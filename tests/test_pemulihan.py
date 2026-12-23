import numpy as np
import pytest

from src.pemulihan import (
    kebiasaan_deret, profil_jam, pulihkan_profil, ringkas, stok_terbatas, tempel_pola,
)


def a(*x):
    return np.array(x, dtype=float)


def test_contoh_rancangan():
    # 60% hari sudah lewat, tercatat 6 unit
    assert pulihkan_profil(a(6), a(0.6), a(0.4), a(5))[0] == pytest.approx(10)


def test_hari_lengkap_tidak_berubah():
    assert pulihkan_profil(a(7), a(1), a(0), a(3), kuat=0.5)[0] == pytest.approx(7)


def test_habis_sepanjang_hari_pakai_kebiasaan():
    assert pulihkan_profil(a(0), a(0), a(1), a(4))[0] == pytest.approx(4)


def test_tidak_pernah_di_bawah_tercatat():
    rng = np.random.default_rng(0)
    ada = rng.random(500)
    catat = rng.random(500) * 5
    hasil = pulihkan_profil(catat, ada, 1 - ada, rng.random(500), kuat=0.3)
    assert (hasil >= catat - 1e-9).all() and np.isfinite(hasil).all()


def test_profil_berjumlah_satu_dan_produk_sepi_ikut_kategori():
    jual = np.array([[90.0, 10.0], [0.0, 0.0]])
    p = profil_jam(jual, np.array([True, True]), np.array([0, 1]), np.array([0, 0]))
    assert p.sum(1) == pytest.approx([1, 1])
    assert p[1, 0] > 0.7


def test_kebiasaan_hanya_memakai_hari_lain_di_jendela():
    x, satu = np.arange(1.0, 11.0), np.ones(10)
    m = kebiasaan_deret(x, satu, n_hari=10, akhir=7, jendela=3)
    umum = x[:8].mean()
    assert m[5] == pytest.approx((3 + 4 + 5 + umum) / 4)
    assert m[9] == pytest.approx((6 + 7 + 8 + umum) / 4)
    assert m[0] == pytest.approx((2 + 3 + umum) / 3)


def test_kebiasaan_tidak_melihat_setelah_akhir():
    x, satu = np.arange(1.0, 11.0), np.ones(10)
    y = x.copy()
    y[8:] = 999
    a1 = kebiasaan_deret(x, satu, 10, 7, 3)
    a2 = kebiasaan_deret(y, satu, 10, 7, 3)
    assert a1 == pytest.approx(a2)


def test_stok_terbatas_menyembunyikan_jam_setelah_habis():
    hilang = stok_terbatas(np.array([[2.0, 1.0, 4.0]]), a(3))
    assert hilang.tolist() == [[False, False, True]]


def test_ringkas_dan_tempel_pola():
    jual = np.array([[1.0, 2.0]])
    hilang = np.array([[False, True]])
    assert [v[0] for v in ringkas(jual, hilang, np.array([[0.3, 0.7]]))] == [1.0, 0.3, 0.7]
    nyata = np.array([[False, False], [False, True], [True, False]])
    hasil = tempel_pola(nyata, np.array([0, 0, 1]), np.array([0]), np.random.default_rng(1))
    assert hasil.tolist() == [[False, True]]
