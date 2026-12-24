"""Clean, deduplicate and split UNSW-NB15 by time into Parquet files.

Run from the repository root: python -m ml.data.prepare

Train is everything before 08:00 UTC on 18 February 2015, validation is 08:00 to
10:00 and test is 10:00 onwards. The lab's attack schedule repeats every two
hours, so validation and test each cover at least one full cycle.
"""

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.data.paths import data_dir, raw_dir
from ml.data.schema import read_chunks
from ml.features.preprocess import FEATURES, clean_features, clean_labels

REPORT = Path(__file__).parents[2] / "docs" / "data" / "unsw_nb15_splits.json"
VALIDATION_START = pd.Timestamp("2015-02-18T08:00Z")
TEST_START = pd.Timestamp("2015-02-18T10:00Z")
# The ct_* features count over the previous 100 connections (a few seconds of
# traffic). Dropping a minute after each boundary stops them spanning two splits.
GAP_SECONDS = 60


def processed_dir() -> Path:
    return data_dir() / "processed" / "unsw-nb15"


def assign_split(stime: pd.Series) -> pd.Series:
    """Label each epoch second as train, validation, test or gap."""
    validation, test = VALIDATION_START.timestamp(), TEST_START.timestamp()
    split = pd.Series("train", index=stime.index)
    split[stime >= validation] = "validation"
    split[stime >= test] = "test"
    for boundary in (validation, test):
        split[stime.between(boundary, boundary + GAP_SECONDS, inclusive="left")] = "gap"
    return split


def save_minute_counts(minutes: Counter, path: Path) -> None:
    """Save flows per minute and category, the input for forecasting.

    This keeps the gap minutes, because a time series must not have holes.
    """
    counts = pd.Series(minutes, name="flows").rename_axis(["minute", "category"])
    counts.unstack(fill_value=0).to_parquet(path)


def prepare(paths: Iterable[Path], folder: Path, chunk_rows: int = 100_000) -> dict:
    """Write one Parquet file per split and return a summary of what was kept."""
    folder.mkdir(parents=True, exist_ok=True)
    seen = np.array([], dtype="uint64")
    behaviour: dict[str, list[np.ndarray]] = {"train": [], "validation": [], "test": []}
    counts: dict[str, Counter] = {name: Counter() for name in behaviour}
    writers: dict[str, pq.ParquetWriter] = {}
    minutes: Counter = Counter()
    duplicates = in_gap = 0

    try:
        for path in paths:
            for chunk in read_chunks(path, chunk_rows):
                hashes = pd.util.hash_pandas_object(chunk, index=False)
                keep = ~hashes.duplicated() & ~hashes.isin(seen)
                duplicates += int((~keep).sum())
                seen = np.concatenate([seen, hashes[keep].to_numpy()])
                chunk = chunk[keep]

                clean = pd.concat([clean_features(chunk), clean_labels(chunk)], axis=1)
                clean["stime"] = chunk["stime"].astype("int64")
                # Only for grouping flows into per-host sequences; not a feature.
                clean["source"] = chunk["srcip"]
                minutes.update(
                    zip(clean["stime"] // 60 * 60, clean["category"], strict=True)
                )
                split = assign_split(chunk["stime"])
                in_gap += int((split == "gap").sum())

                for name, rows in behaviour.items():
                    part = clean[split == name]
                    if part.empty:
                        continue
                    rows.append(
                        pd.util.hash_pandas_object(
                            part[FEATURES], index=False
                        ).to_numpy()
                    )
                    counts[name].update(part["category"].tolist())
                    table = pa.Table.from_pandas(part, preserve_index=False)
                    if name not in writers:
                        writers[name] = pq.ParquetWriter(
                            folder / f"{name}.parquet", table.schema
                        )
                    writers[name].write_table(table)
    finally:
        for writer in writers.values():
            writer.close()

    save_minute_counts(minutes, folder / "minutes.parquet")
    train_rows = np.unique(np.concatenate(behaviour["train"]))
    summary = {
        "validation_start": VALIDATION_START.isoformat(),
        "test_start": TEST_START.isoformat(),
        "gap_seconds": GAP_SECONDS,
        "exact_duplicates_removed": duplicates,
        "rows_removed_in_gaps": in_gap,
        "features": FEATURES,
        "splits": {},
    }
    for name, count in counts.items():
        total = sum(count.values())
        hashes = np.concatenate(behaviour[name]) if behaviour[name] else np.array([])
        summary["splits"][name] = {
            "rows": total,
            "attack_rate": round(1 - count["Normal"] / total, 4) if total else None,
            "categories": dict(count.most_common()),
        }
        if name != "train" and total:
            overlap = float(np.isin(hashes, train_rows).mean())
            summary["splits"][name]["share_identical_to_a_train_row"] = round(
                overlap, 4
            )
    return summary


def main() -> None:
    paths = sorted(raw_dir().glob("UNSW-NB15_[1-4].csv"))
    if len(paths) != 4:
        raise SystemExit("Raw files missing. Run: python -m ml.data.download")
    summary = prepare(paths, processed_dir())
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary["splits"], indent=2))


if __name__ == "__main__":
    main()
