import numpy as np
import pandas as pd
import pytest

from src.data import JAM_BUKA, KUNCI, MENTAH, muat

pytestmark = pytest.mark.skipif(
    not (MENTAH / "eval.parquet").exists(), reason="data belum diunduh"
)
RENTANG = {
    "train": ("2024-03-28", "2024-06-25", 90),
    "eval": ("2024-06-26", "2024-07-02", 7),
}


@pytest.fixture(scope="module", params=["train", "eval"])
def data(request):
    return request.param, *muat(request.param)


def test_status_satu_berarti_habis(data):
    _, df, _, habis = data
    assert set(np.unique(habis)) == {0, 1}
    assert (habis[:, JAM_BUKA].sum(1) == df["stock_hour6_22_cnt"]).all()


def test_total_jam_sama_dengan_harian(data):
    _, df, jual, _ = data
    assert np.abs(jual.sum(1) - df["sale_amount"]).max() < 0.01


def test_deret_lengkap(data):
    split, df, _, _ = data
    awal, akhir, hari = RENTANG[split]
    assert df["dt"].min() == pd.Timestamp(awal)
    assert df["dt"].max() == pd.Timestamp(akhir)
    assert not df.duplicated([*KUNCI, "dt"]).any()
    assert (df.groupby(KUNCI).size() == hari).all()
