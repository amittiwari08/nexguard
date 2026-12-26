"""The saved attack volume model."""

import logging
from pathlib import Path

import joblib
from ml.forecasting.inference import VolumeForecaster

logger = logging.getLogger("nexguard.forecaster")


class Forecaster:
    def __init__(self, saved: dict):
        # The LSTM had the lowest validation error of all the compared methods.
        self.model = VolumeForecaster(saved["lstm"])
        self.categories = self.model.columns
        self.high_risk: float = saved["metadata"]["high_risk"]


def load_forecaster(models_dir: Path) -> Forecaster | None:
    path = models_dir / "forecasting.joblib"
    if not path.is_file():
        logger.warning("No trained forecasting model")
        return None
    return Forecaster(joblib.load(path))
