"""Load the prepared splits within a small memory budget."""

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from ml.data.schema import NORMAL


def load_split(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path)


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
    parts, offset = [], 0
    for batch in pq.ParquetFile(path).iter_batches(batch_size=100_000):
        frame = batch.to_pandas()
        parts.append(frame[keep[offset : offset + len(frame)]])
        offset += len(frame)

    sample = pd.concat(parts, ignore_index=True)
    normal_weight = len(normal_positions) / size
    sample["weight"] = np.where(sample["category"] == NORMAL, normal_weight, 1.0)
    return sample
