"""Timestamp parsing that refuses to guess.

Letting pandas infer formats is unsafe for network datasets:
- "03/07/2017" (3 July, day first) is silently read as 7 March;
- Unix epoch seconds are silently read as nanoseconds, landing in 1970.

Either error would corrupt time-ordered splits and forecasting without
raising anything.
"""

from typing import Literal

import pandas as pd

DateOrder = Literal["dmy", "mdy"]

_SLASH_DATE = r"^(\d{1,2})/(\d{1,2})/\d{4}"

# Plausible epoch seconds: 2001-09-09 to 2100-01-01.
_EPOCH_MIN = 1_000_000_000
_EPOCH_MAX = 4_102_444_800


def _infer_date_order(first: pd.Series, second: pd.Series) -> DateOrder:
    """Infer the order from components above 12, which cannot be months."""
    first_is_day = bool((first > 12).any())
    second_is_day = bool((second > 12).any())

    if first_is_day and second_is_day:
        raise ValueError(
            "Timestamps mix day-first and month-first dates. "
            "Convert them to ISO 8601 (YYYY-MM-DD HH:MM:SS)."
        )
    if not first_is_day and not second_is_day:
        raise ValueError(
            "Ambiguous timestamps: dates such as 03/07/2017 could be day-first "
            "or month-first. Set date_order to 'dmy' or 'mdy', or use ISO 8601."
        )
    return "dmy" if first_is_day else "mdy"


def parse_timestamps(
    values: pd.Series, date_order: DateOrder | None = None
) -> pd.Series:
    """Parse ISO 8601, slash-separated dates, or epoch seconds into UTC.

    Values without a timezone are assumed to be UTC. Unparseable values become
    NaT so the caller can count them as invalid rows. Raises ValueError when
    the day/month order cannot be determined.
    """
    text = values.astype("string").str.strip()
    result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns, UTC]")

    numeric = pd.to_numeric(text, errors="coerce").astype("Float64")
    is_epoch = numeric.between(_EPOCH_MIN, _EPOCH_MAX).fillna(False).astype(bool)
    is_number = numeric.notna()
    if is_epoch.any():
        result.loc[is_epoch] = pd.to_datetime(
            numeric[is_epoch].astype("float64"), unit="s", utc=True
        ).astype("datetime64[ns, UTC]")

    parts = text.str.extract(_SLASH_DATE)
    is_slash = parts[0].notna()
    if is_slash.any():
        order = date_order or _infer_date_order(
            parts.loc[is_slash, 0].astype("int64"),
            parts.loc[is_slash, 1].astype("int64"),
        )
        day_month = "%d/%m/%Y" if order == "dmy" else "%m/%d/%Y"
        # Explicit formats: a wrong order gives NaT instead of a silent swap.
        for time_format in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"):
            pending = is_slash & result.isna()
            if not pending.any():
                break
            result.loc[pending] = pd.to_datetime(
                text[pending],
                format=f"{day_month} {time_format}",
                errors="coerce",
                utc=True,
            ).astype("datetime64[ns, UTC]")

    is_other = ~is_number & ~is_slash
    if is_other.any():
        result.loc[is_other] = pd.to_datetime(
            text[is_other], format="ISO8601", errors="coerce", utc=True
        ).astype("datetime64[ns, UTC]")

    return result
