import numpy as np
import pandas as pd

from ml.data.schema import NORMAL
from ml.forecasting import train
from ml.forecasting.series import (
    find_period,
    future_attacks,
    history_features,
    regular_minutes,
    seasonal_forecast,
)
from ml.forecasting.train import SESSION_START, split_masks


def synthetic_counts(minutes=740, period=100):
    """Synthetic counts with a burst that repeats every `period` minutes."""
    random = np.random.default_rng(0)
    time = np.arange(minutes)
    return pd.DataFrame(
        {
            NORMAL: random.poisson(1000, minutes),
            "DoS": random.poisson(50 + 300 * (time % period < 10)),
        },
        index=pd.date_range(SESSION_START, periods=minutes, freq="min"),
    )


def test_missing_minutes_become_zero():
    start = int(SESSION_START.timestamp())
    counts = pd.DataFrame({NORMAL: [5, 7]}, index=[start, start + 180])
    assert regular_minutes(counts, SESSION_START)[NORMAL].tolist() == [5, 0, 0, 7]


def test_target_is_the_next_five_minutes():
    target = future_attacks(pd.Series(range(10)))
    assert target[0] == 1 + 2 + 3 + 4 + 5
    assert target.isna().tolist() == [False] * 5 + [True] * 5


def test_forecast_inputs_never_see_the_future():
    counts = synthetic_counts()
    changed = counts.copy()
    changed.iloc[401:] = 99_999
    pd.testing.assert_frame_equal(
        history_features(counts).iloc[:401], history_features(changed).iloc[:401]
    )
    before = seasonal_forecast(counts["DoS"], 100).iloc[:401]
    after = seasonal_forecast(changed["DoS"], 100).iloc[:401]
    pd.testing.assert_series_equal(before, after)


def test_period_is_recovered():
    assert abs(find_period(synthetic_counts()["DoS"]) - 100) <= 1


def test_splits_do_not_share_target_minutes():
    index = synthetic_counts().index
    masks = split_masks(index)
    minute = pd.Timedelta(minutes=1)
    for earlier, later in (("train", "validation"), ("validation", "test")):
        assert index[masks[earlier]].max() + 5 * minute < index[masks[later]].min()


def test_schedule_helps_when_the_data_repeats(monkeypatch):
    monkeypatch.setattr(train, "LSTM_SEEDS", (train.SEED,))
    report, _ = train.run(synthetic_counts())
    results = report["results"]
    assert (
        results["seasonal_repeat"]["test"]["mae"]
        < results["persistence"]["test"]["mae"]
    )
