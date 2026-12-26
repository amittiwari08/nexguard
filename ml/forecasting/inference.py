"""Run the saved volume LSTM with NumPy, so that serving it does not need PyTorch."""

import numpy as np
import pandas as pd

from ml.forecasting.series import HISTORY


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-x))


class VolumeForecaster:
    def __init__(self, saved: dict):
        self.columns: list[str] = saved["columns"]
        self.mean, self.std = saved["mean"], saved["std"]
        self.centre: float = saved["centre"]
        self.weights = {name: np.asarray(w) for name, w in saved["state"].items()}

    def forecast(self, counts: pd.DataFrame) -> float:
        """Estimate attacks in the next five minutes from the last HISTORY minutes."""
        if len(counts) < HISTORY:
            raise ValueError(f"A forecast needs at least {HISTORY} minutes of counts.")
        recent = counts[self.columns].tail(HISTORY).to_numpy(dtype="float32")
        steps = (np.log1p(recent) - self.mean) / self.std

        w = self.weights
        hidden = memory = np.zeros(w["output.weight"].shape[1], dtype="float32")
        for x in steps:
            gates = (
                w["lstm.weight_ih_l0"] @ x
                + w["lstm.bias_ih_l0"]
                + w["lstm.weight_hh_l0"] @ hidden
                + w["lstm.bias_hh_l0"]
            )
            # PyTorch stores the four parts in this order.
            write, keep, candidate, read = np.split(gates, 4)
            memory = _sigmoid(keep) * memory + _sigmoid(write) * np.tanh(candidate)
            hidden = _sigmoid(read) * np.tanh(memory)
        log_volume = (w["output.weight"] @ hidden + w["output.bias"])[0] + self.centre
        return max(float(np.expm1(log_volume)), 0.0)
