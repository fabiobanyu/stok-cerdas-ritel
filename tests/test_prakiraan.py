import copy

import numpy as np
import pandas as pd
import pytest

from src.prakiraan import (
    HORIZON, KUANTIL, ModelKuantil, Panel, ambil, aturan_sederhana, biaya, buat_fitur, susun_latih,
)

ASAL = 40


@pytest.fixture
def panel():
    rng = np.random.default_rng(0)
    n, t = 60, 60
    statis = pd.DataFrame({"store_id": np.arange(n) % 6, "product_id": np.arange(n) % 10,
                           "city_id": np.arange(n) % 3, "first_category_id": np.arange(n) % 2,
                           "second_category_id": np.arange(n) % 5})
    return Panel(rng.gamma(2, 1, (n, t)), rng.random((n, t)) * 0.5, rng.uniform(0.6, 1, (n, t)),
                 rng.integers(0, 2, (n, t)).astype(float), rng.integers(0, 2, (n, t)).astype(float),
                 np.arange(t) % 7, statis)


def test_masa_depan_tidak_bocor(panel):
    lain = copy.deepcopy(panel)
    lain.permintaan[:, ASAL + 1:] = 999
    lain.habis[:, ASAL + 1:] = 1
    pd.testing.assert_frame_equal(buat_fitur(panel, ASAL), buat_fitur(lain, ASAL))
    a, b = aturan_sederhana(panel, ASAL), aturan_sederhana(lain, ASAL)
    assert all((a[k] == b[k]).all() for k in a)


def test_lag_mengambil_hari_yang_sama(panel):
    x = buat_fitur(panel, ASAL)
    b = x[(x["deret"] == 3) & (x["horizon"] == 5)].iloc[0]
    assert b["indeks_hari"] == ASAL + 5
    assert b["lag1"] * b["tingkat"] == pytest.approx(panel.permintaan[3, ASAL + 5 - 7])
    assert b["lag2"] * b["tingkat"] == pytest.approx(panel.permintaan[3, ASAL + 5 - 14])


def test_urutan_aturan_sederhana_sama_dengan_fitur(panel):
    x = buat_fitur(panel, ASAL)
    m = aturan_sederhana(panel, ASAL)["Minggu lalu"][:, 0]
    assert m == pytest.approx(x["lag1"] * x["tingkat"])
    assert len(m) == 60 * HORIZON


def test_kuantil_tidak_bersilang_dan_tidak_negatif(panel):
    x = susun_latih(panel, [30, 35], np.random.default_rng(1), 10_000)
    m = ModelKuantil(n_estimators=15, min_child_samples=5).latih(x, ambil(panel.permintaan, x))
    y = m.prakirakan(buat_fitur(panel, ASAL))
    assert y.shape == (60 * HORIZON, len(KUANTIL))
    assert (np.diff(y, axis=1) >= 0).all() and (y >= 0).all()


def test_hari_habis_penuh_tidak_menjadi_sasaran(panel):
    panel.habis[0, :] = 1
    x = susun_latih(panel, [30], np.random.default_rng(1), 10_000)
    assert 0 not in x["deret"].unique()


def test_biaya():
    # Cu:Co = 3:1, kurang 2 unit lebih mahal daripada lebih 2 unit
    assert biaya(np.array([8.0, 12.0]), np.array([10.0, 10.0]), 0.75).tolist() == [1.5, 0.5]
