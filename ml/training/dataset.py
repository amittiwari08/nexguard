"""Load the prepared splits within a small memory budget."""

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.data.schema import NORMAL
from ml.features.sequences import host_windows


def load_split(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path)


def load_rows(path: Path, keep: np.ndarray) -> pd.DataFrame:
    """Load only the rows marked True, holding one batch in memory at a time."""
    parts, offset = [], 0
    for batch in pq.ParquetFile(path).iter_batches(batch_size=100_000):
        mask = keep[offset : offset + batch.num_rows]
        offset += batch.num_rows
        if mask.any():
            parts.append(batch.filter(pa.array(mask)).to_pandas())
    return pd.concat(parts, ignore_index=True)


def load_training_sample(path: Path, normal_rows: int, seed: int) -> pd.DataFrame:
    """Keep every attack and a random sample of normal flows.

    The added "weight" column scales the sampled normal flows back to their true
    share, so models still learn realistic attack probabilities.
    """
    category = pq.read_table(path, columns=["category"])["category"].to_pandas()
    is_normal = (category == NORMAL).to_numpy()
    normal_positions = np.flatnonzero(is_normal)
    size = min(normal_rows, len(normal_positions))
    chosen = np.random.default_rng(seed).choice(normal_positions, size, replace=False)

    keep = ~is_normal
    keep[chosen] = True
    sample = load_rows(path, keep)
    normal_weight = len(normal_positions) / size
    sample["weight"] = np.where(sample["category"] == NORMAL, normal_weight, 1.0)
    return sample


def load_normal_windows(
    path: Path, length: int, max_span_seconds: int, count: int, seed: int
) -> pd.DataFrame:
    """Load attack-free per-host sequences, one complete window after another.

    Only three small columns are read to choose the windows; full rows are then
    loaded for the chosen windows alone.
    """
    index = pq.read_table(path, columns=["source", "stime", "label"]).to_pandas()
    windows = host_windows(index, length, max_span_seconds)
    windows = windows[~index["label"].to_numpy()[windows].any(axis=1)]
    size = min(count, len(windows))
    chosen = np.random.default_rng(seed).choice(len(windows), size, replace=False)
    positions = windows[chosen].ravel()

    keep = np.zeros(len(index), dtype=bool)
    keep[positions] = True
    # load_rows returns file order; map back to window order.
    order = np.searchsorted(np.flatnonzero(keep), positions)
    return load_rows(path, keep).iloc[order].reset_index(drop=True)
