"""Turn per-minute flow counts into forecasting inputs and targets."""

import pandas as pd

from ml.data.schema import NORMAL

HORIZON = 5  # Forecast the number of attacks in the next five minutes.
HISTORY = 30  # Minutes of history each forecast may use.


def regular_minutes(counts: pd.DataFrame, start: pd.Timestamp) -> pd.DataFrame:
    """Return one row per minute from start; minutes without traffic are zeros."""
    counts = counts.set_axis(pd.to_datetime(counts.index, unit="s", utc=True))
    counts = counts[counts.index >= start]
    every_minute = pd.date_range(counts.index[0], counts.index[-1], freq="min")
    return counts.reindex(every_minute, fill_value=0)


def attacks_per_minute(counts: pd.DataFrame) -> pd.Series:
    return counts.drop(columns=NORMAL).sum(axis=1)


def future_attacks(attacks: pd.Series) -> pd.Series:
    """Attacks in the HORIZON minutes after each minute (NaN near the end)."""
    return attacks.rolling(HORIZON).sum().shift(-HORIZON)


def history_features(counts: pd.DataFrame) -> pd.DataFrame:
    """Describe the past only: every value is known when the forecast is made."""
    attacks = attacks_per_minute(counts)
    features = {f"attacks_lag_{lag}": attacks.shift(lag) for lag in range(6)}
    for window in (5, 15, HISTORY):
        features[f"attacks_mean_{window}"] = attacks.rolling(window).mean()
    features["attacks_std_15"] = attacks.rolling(15).std()
    features["normal_mean_5"] = counts[NORMAL].rolling(5).mean()
    features["attack_share_5"] = attacks.rolling(5).sum() / counts.sum(axis=1).rolling(
        5
    ).sum().clip(lower=1)
    for category in counts.columns.drop(NORMAL):
        features[f"{category.lower()}_mean_5"] = counts[category].rolling(5).mean()
    return pd.DataFrame(features)


def seasonal_forecast(attacks: pd.Series, period: int) -> pd.Series:
    """What happened in the same five minutes, one period earlier."""
    if period < HORIZON:
        raise ValueError("The period must be at least as long as the horizon.")
    return future_attacks(attacks).shift(period)


def find_period(attacks: pd.Series, shortest: int = 60, longest: int = 180) -> int:
    """Pick the repeat period with the strongest correlation. Use training data."""
    totals = attacks.rolling(HORIZON).sum()
    return max(
        range(shortest, longest + 1), key=lambda lag: totals.corr(totals.shift(lag))
    )
