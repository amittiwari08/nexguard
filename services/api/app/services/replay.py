"""Recorded UNSW-NB15 test traffic, for demonstrations without a live network."""

import logging
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from ml.data.schema import NORMAL
from ml.features.preprocess import FEATURES
from ml.forecasting.series import (
    HISTORY,
    HORIZON,
    attacks_per_minute,
    future_attacks,
    regular_minutes,
)

from app.schemas.predictions import FlowFeatures
from app.schemas.replay import ForecastPoint, RecordedFlow
from app.services.forecaster import Forecaster

logger = logging.getLogger("nexguard.replay")

MAX_FLOWS = 20_000


class ReplaySource:
    """Reads the prepared files on first use, and only a small part of them."""

    def __init__(self, folder: Path):
        self.flows_path = folder / "test.parquet"
        self.minutes_path = folder / "minutes.parquet"
        self._forecasts: list[ForecastPoint] | None = None

    @property
    def available(self) -> bool:
        return self.flows_path.is_file()

    @cached_property
    def _flows(self) -> pd.DataFrame:
        columns = [*FEATURES, "stime", "category"]
        batches = pq.ParquetFile(self.flows_path).iter_batches(
            batch_size=MAX_FLOWS, columns=columns
        )
        flows = pa.Table.from_batches([next(batches)]).to_pandas()
        logger.info("Loaded %d recorded flows", len(flows))
        return flows.sort_values("stime", kind="stable", ignore_index=True)

    @property
    def total(self) -> int:
        return len(self._flows)

    def flows(self, start: int, count: int) -> list[RecordedFlow]:
        return [
            RecordedFlow(
                position=position,
                recorded_at=pd.Timestamp(row["stime"], unit="s", tz="UTC"),
                actual_type=None if row["category"] == NORMAL else row["category"],
                features=FlowFeatures(**{name: row[name] for name in FEATURES}),
            )
            for position, row in enumerate(
                self._flows.iloc[start : start + count].to_dict("records"), start
            )
        ]

    def forecasts(self, forecaster: Forecaster, begin: pd.Timestamp) -> list:
        """Compare forecasts with what then happened, for every test minute."""
        if self._forecasts is None:
            counts = pd.read_parquet(self.minutes_path)
            day = begin.normalize()
            counts = regular_minutes(counts, day)
            actual = future_attacks(attacks_per_minute(counts))
            positions = np.flatnonzero((counts.index >= begin) & actual.notna())
            self._forecasts = [
                ForecastPoint(
                    made_at=counts.index[position],
                    forecast=round(
                        forecaster.model.forecast(
                            counts.iloc[position - HISTORY + 1 : position + 1]
                        ),
                        1,
                    ),
                    actual=int(actual.iloc[position]),
                    last_period=int(
                        attacks_per_minute(
                            counts.iloc[position - HORIZON + 1 : position + 1]
                        ).sum()
                    ),
                )
                for position in positions
                if position >= HISTORY - 1
            ]
        return self._forecasts
