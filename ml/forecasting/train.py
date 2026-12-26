"""Compare forecasts of attack volume over the next five minutes.

Run from the repository root: python -m ml.forecasting.train

Uses the February capture session, with the same time boundaries as the
classifiers. A forecast is an estimate from past counts. It does not predict
individual attacks.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import HistGradientBoostingRegressor
from torch import nn
from torch.nn import functional

from ml.data.paths import data_dir
from ml.data.prepare import TEST_START, VALIDATION_START, processed_dir
from ml.forecasting.series import (
    HISTORY,
    HORIZON,
    attacks_per_minute,
    find_period,
    future_attacks,
    history_features,
    regular_minutes,
    seasonal_forecast,
)
from ml.training.torch_loop import fit

REPORT = Path(__file__).parents[2] / "docs" / "experiments" / "forecasting.json"
SESSION_START = pd.Timestamp("2015-02-18T00:00Z")
SEED = 42
LSTM_SEEDS = (42, 1, 2, 3, 4)  # Little data, so check that luck is not the cause.
BOOSTING = {
    "loss": "poisson",
    "max_iter": 100,
    "learning_rate": 0.05,
    "max_leaf_nodes": 8,
    "min_samples_leaf": 15,
    "l2_regularization": 1.0,
}


class VolumeLSTM(nn.Module):
    """Read HISTORY minutes of counts and output the log of the next volume."""

    def __init__(self, inputs: int, hidden: int = 16):
        super().__init__()
        self.lstm = nn.LSTM(inputs, hidden, batch_first=True)
        self.output = nn.Linear(hidden, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        steps, _ = self.lstm(x)  # (B, minutes, inputs) -> (B, minutes, hidden)
        return self.output(steps[:, -1]).squeeze(1)


def split_masks(index: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    """Assign forecast times so that no target reaches into the next split."""
    reach = pd.Timedelta(minutes=HORIZON)
    return {
        "train": np.asarray(index + reach < VALIDATION_START),
        "validation": np.asarray(
            (index >= VALIDATION_START) & (index + reach < TEST_START)
        ),
        "test": np.asarray(index >= TEST_START),
    }


def scores(actual: pd.Series, forecast: pd.Series, high_risk: float) -> dict:
    """Error in attacks per five minutes, plus skill at flagging busy periods."""
    error = forecast - actual
    busy, flagged = actual >= high_risk, forecast >= high_risk
    hits = int((busy & flagged).sum())
    return {
        "mae": round(float(error.abs().mean()), 1),
        "rmse": round(float(np.sqrt((error**2).mean())), 1),
        "high_risk_precision": round(hits / max(int(flagged.sum()), 1), 3),
        "high_risk_recall": round(hits / max(int(busy.sum()), 1), 3),
    }


def lstm_forecast(counts, target, masks, usable, seed) -> tuple[pd.Series, dict, dict]:
    """Return forecasts, training history and everything needed to reuse the model."""
    torch.manual_seed(seed)
    logged = np.log1p(counts.to_numpy(dtype="float32"))
    known = masks["train"]
    mean, std = logged[known].mean(axis=0), logged[known].std(axis=0) + 1e-6
    scaled = (logged - mean) / std

    ends = np.flatnonzero(usable)
    x = torch.from_numpy(
        np.stack([scaled[end - HISTORY + 1 : end + 1] for end in ends])
    )
    y = torch.from_numpy(np.log1p(target.to_numpy(dtype="float32")[ends]))
    centre = y[torch.from_numpy(masks["train"][ends])].mean()
    parts = {
        name: torch.from_numpy(np.flatnonzero(masks[name][ends]))
        for name in ("train", "validation")
    }

    def loss_on(rows):
        return lambda m, i: functional.l1_loss(m(x[rows[i]]) + centre, y[rows[i]])

    model = VolumeLSTM(x.shape[2])
    history = fit(
        model,
        loss_on(parts["train"]),
        len(parts["train"]),
        loss_on(parts["validation"]),
        len(parts["validation"]),
        epochs=100,
        batch_size=32,
        learning_rate=3e-3,
        patience=10,
        seed=seed,
    )
    with torch.inference_mode():
        values = np.expm1((model(x) + centre).numpy())
    saved = {
        # NumPy arrays, so that the API can load them without PyTorch.
        "state": {name: w.numpy() for name, w in model.state_dict().items()},
        "columns": list(counts.columns),
        "mean": mean,
        "std": std,
        "centre": float(centre),
    }
    forecast = pd.Series(values, index=target.index[ends]).reindex(target.index)
    return forecast, history, saved


def run(counts: pd.DataFrame) -> tuple[dict, dict]:
    """Return the report and the fitted models."""
    attacks = attacks_per_minute(counts)
    target = future_attacks(attacks)
    masks = split_masks(counts.index)
    before_validation = attacks[counts.index < VALIDATION_START]
    period = find_period(before_validation)

    features = history_features(counts)
    seasonal = seasonal_forecast(attacks, period)
    with_schedule = features.assign(one_period_ago=seasonal)
    has_history = np.arange(len(counts)) >= HISTORY - 1
    usable = has_history & target.notna().to_numpy()

    forecasts = {
        "persistence": attacks.rolling(HORIZON).sum(),
        "moving_average_30": attacks.rolling(HISTORY).mean() * HORIZON,
        "seasonal_repeat": seasonal,
    }
    models = {}
    for name, inputs in (
        ("boosting", features),
        ("boosting_with_schedule", with_schedule),
    ):
        rows = masks["train"] & usable & inputs.notna().all(axis=1).to_numpy()
        model = HistGradientBoostingRegressor(**BOOSTING, random_state=SEED)
        model.fit(inputs[rows], target[rows])
        forecasts[name] = pd.Series(model.predict(inputs), index=counts.index)
        models[name] = model
    by_seed = {
        seed: lstm_forecast(counts, target, masks, usable, seed) for seed in LSTM_SEEDS
    }
    forecasts["lstm"], lstm_history, models["lstm"] = by_seed[SEED]

    high_risk = float(target[masks["train"] & usable].quantile(0.75))
    report = {
        "horizon_minutes": HORIZON,
        "repeat_period_minutes_from_training": period,
        "high_risk_at_least": high_risk,
        "parameters": BOOSTING,
        "lstm_training": lstm_history,
        "forecast_times": {},
        "results": {name: {} for name in forecasts},
    }
    for split in ("validation", "test"):
        rows = masks[split] & usable
        report["forecast_times"][split] = int(rows.sum())
        for name, forecast in forecasts.items():
            report["results"][name][split] = scores(
                target[rows], forecast[rows], high_risk
            )
    test_rows = masks["test"] & usable
    report["lstm_test_by_seed"] = {
        str(seed): scores(target[test_rows], forecast[test_rows], high_risk)
        for seed, (forecast, _, _) in by_seed.items()
    }
    models["metadata"] = {"high_risk": high_risk, "period": period}
    return report, models


def main() -> None:
    counts = pd.read_parquet(processed_dir() / "minutes.parquet")
    report, models = run(regular_minutes(counts, SESSION_START))
    joblib.dump(models, data_dir() / "models" / "forecasting.joblib", compress=3)
    text = json.dumps(report, indent=2, allow_nan=False)
    REPORT.write_text(text + "\n", encoding="utf-8")
    print({k: v for k, v in report.items() if k != "results"})
    for name, result in report["results"].items():
        print(f"{name:24} val={result['validation']} test={result['test']}")


if __name__ == "__main__":
    main()
