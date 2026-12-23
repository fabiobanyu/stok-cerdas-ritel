from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

AKAR = Path(__file__).resolve().parents[1]
MENTAH = AKAR / "data" / "raw"
OLAHAN = AKAR / "data" / "processed"
TABEL = AKAR / "reports" / "tables"
GAMBAR = AKAR / "reports" / "figures"

JAM_BUKA = slice(6, 22)
SEED = 20261223
AKHIR_LATIH = pd.Timestamp("2024-06-11")
AKHIR_VALIDASI = pd.Timestamp("2024-06-25")
KUNCI = ["store_id", "product_id"]


def _matriks(kolom, dtype):
    daftar = kolom.combine_chunks()
    panjang = np.diff(daftar.offsets.to_numpy())
    if not (panjang == 24).all():
        raise ValueError("ada baris yang tidak berisi 24 jam")
    return daftar.flatten().to_numpy(zero_copy_only=False).astype(dtype).reshape(-1, 24)


def _olah(split):
    p = pq.ParquetFile(MENTAH / f"{split}.parquet")
    potong = [p.read_row_group(i) for i in range(p.num_row_groups)]
    jual = np.concatenate([_matriks(t["hours_sale"], "float32") for t in potong])
    habis = np.concatenate([_matriks(t["hours_stock_status"], "int8") for t in potong])
    df = pd.concat([t.drop_columns(["hours_sale", "hours_stock_status"]).to_pandas()
                    for t in potong], ignore_index=True)
    df["dt"] = pd.to_datetime(df["dt"])
    for k in df.columns.drop("dt"):
        df[k] = df[k].astype("float32" if df[k].dtype.kind == "f" else "int32")
    urut = df.sort_values([*KUNCI, "dt"]).index.to_numpy()
    return df.loc[urut].reset_index(drop=True), jual[urut], habis[urut]


def muat(split):
    """Data urut toko, produk, tanggal. Salinan ringkas dibuat sekali di data/processed."""
    jalur = [OLAHAN / f"{split}{n}" for n in (".parquet", "_jual.npy", "_habis.npy")]
    if not all(j.exists() for j in jalur):
        OLAHAN.mkdir(parents=True, exist_ok=True)
        df, jual, habis = _olah(split)
        df.to_parquet(jalur[0])
        np.save(jalur[1], jual)
        np.save(jalur[2], habis)
    return pd.read_parquet(jalur[0]), np.load(jalur[1], mmap_mode="r"), np.load(jalur[2], mmap_mode="r")
