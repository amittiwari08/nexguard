"""Profile the raw UNSW-NB15 files in chunks and save the result as JSON.

Run from the repository root: python -m ml.data.profile
"""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from ml.data.paths import raw_dir
from ml.data.schema import (
    COLUMNS,
    DIRTY_NUMERIC_COLUMNS,
    IDENTIFIER_COLUMNS,
    TEXT_COLUMNS,
    normalise_category,
    read_chunks,
)

REPORT = Path(__file__).parents[2] / "docs" / "data" / "unsw_nb15_profile.json"
BEHAVIOUR_COLUMNS = [
    c for c in COLUMNS if c not in {*IDENTIFIER_COLUMNS, "attack_cat", "label"}
]
FLOAT_COLUMNS = [c for c in COLUMNS if c not in {*TEXT_COLUMNS, *DIRTY_NUMERIC_COLUMNS}]


def _utc(seconds: float) -> str:
    return pd.Timestamp(seconds, unit="s", tz="UTC").isoformat()


def _nested(counts: Counter) -> dict[str, dict[str, int]]:
    """Turn {(outer, inner): n} into {outer: {inner: n}}, sorted by outer key."""
    result: dict[str, dict[str, int]] = {}
    for (outer, inner), count in sorted(counts.items()):
        result.setdefault(str(outer), {})[str(inner)] = int(count)
    return result


def _repeats(hashes: list[np.ndarray]) -> int:
    """Count rows beyond the first occurrence of each 64-bit row hash."""
    values = np.concatenate(hashes)
    return int(len(values) - len(np.unique(values)))


def profile(paths: list[Path], chunk_rows: int = 100_000) -> dict:
    """Aggregate statistics over all files, holding only counts and row hashes."""
    files, row_hashes, behaviour_hashes = [], [], []
    missing, unparseable, infinite = Counter(), Counter(), Counter()
    raw_labels, by_hour, by_source, by_ttl = Counter(), Counter(), Counter(), Counter()
    disagreements = 0

    for path in paths:
        rows, backwards, previous = 0, 0, -np.inf
        start, end = np.inf, -np.inf
        for chunk in read_chunks(path, chunk_rows):
            category = normalise_category(chunk["attack_cat"])
            label = chunk["label"].astype("int64")
            stime = chunk["stime"].to_numpy()

            rows += len(chunk)
            start, end = min(start, stime.min()), max(end, stime.max())
            backwards += int((np.diff(stime, prepend=previous) < 0).sum())
            previous = stime[-1]

            missing.update(chunk.isna().sum().to_dict())
            infinite.update(np.isinf(chunk[FLOAT_COLUMNS]).sum().to_dict())
            for column in DIRTY_NUMERIC_COLUMNS:
                bad = pd.to_numeric(chunk[column], errors="coerce").isna()
                unparseable[column] += int((bad & chunk[column].notna()).sum())

            disagreements += int(((category != "Normal") != (label == 1)).sum())
            raw_labels.update(chunk["attack_cat"].fillna("<blank>").tolist())
            hours = pd.to_datetime(chunk["stime"] // 3600 * 3600, unit="s", utc=True)
            by_hour.update(
                zip(hours.dt.strftime("%Y-%m-%dT%HZ"), category, strict=True)
            )
            by_source.update(zip(chunk["srcip"], label, strict=True))
            by_ttl.update(zip(chunk["sttl"].astype("int64"), label, strict=True))

            row_hashes.append(pd.util.hash_pandas_object(chunk, index=False).to_numpy())
            behaviour_hashes.append(
                pd.util.hash_pandas_object(
                    chunk[BEHAVIOUR_COLUMNS], index=False
                ).to_numpy()
            )
        files.append(
            {
                "name": path.name,
                "rows": rows,
                "start": _utc(start),
                "end": _utc(end),
                "backward_time_steps": backwards,
            }
        )

    categories = Counter()
    for (_, category), count in by_hour.items():
        categories[category] += count

    return {
        "files": files,
        "total_rows": sum(f["rows"] for f in files),
        "categories": dict(categories.most_common()),
        "raw_label_spellings": dict(raw_labels.most_common()),
        "label_category_disagreements": disagreements,
        "missing": {k: int(v) for k, v in missing.items() if v},
        "unparseable_numeric": {k: v for k, v in unparseable.items() if v},
        "infinite": {k: int(v) for k, v in infinite.items() if v},
        "exact_duplicate_rows": _repeats(row_hashes),
        "duplicate_rows_ignoring_identifiers": _repeats(behaviour_hashes),
        "categories_by_hour": _nested(by_hour),
        "label_by_source_ip": _nested(by_source),
        "label_by_source_ttl": _nested(by_ttl),
    }


def main() -> None:
    paths = sorted(raw_dir().glob("UNSW-NB15_[1-4].csv"))
    if len(paths) != 4:
        raise SystemExit("Raw files missing. Run: python -m ml.data.download")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(profile(paths), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {REPORT}")


if __name__ == "__main__":
    main()
