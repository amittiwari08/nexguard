"""Load trained models and their evaluation reports.

Model files are pickles, which can run code when opened. Only files produced by
this project's own training scripts belong in the models folder, and a file path is
never built from user input.
"""

import json
import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

import joblib

from app.core.config import Settings

logger = logging.getLogger("nexguard.models")


@dataclass(frozen=True)
class CatalogEntry:
    title: str
    family: str
    learning: str
    file: str
    report: str = "classical_ml"
    scored_on: str = "flows"


CATALOG = {
    "majority_baseline": CatalogEntry(
        "Always predict normal", "baseline", "baseline", "majority_baseline.joblib"
    ),
    "random_forest": CatalogEntry(
        "Random Forest", "trees", "supervised", "random_forest.joblib"
    ),
    "random_forest_no_ttl": CatalogEntry(
        "Random Forest, no TTL", "trees", "supervised", "random_forest_no_ttl.joblib"
    ),
    "xgboost": CatalogEntry("XGBoost", "trees", "supervised", "xgboost.joblib"),
    "xgboost_no_ttl": CatalogEntry(
        "XGBoost, no TTL", "trees", "supervised", "xgboost_no_ttl.joblib"
    ),
    "ann": CatalogEntry(
        "Neural network (ANN)", "deep_learning", "supervised", "ann.pt", "deep_learning"
    ),
    "cnn": CatalogEntry(
        "1D CNN", "deep_learning", "supervised", "cnn.pt", "deep_learning"
    ),
    "isolation_forest": CatalogEntry(
        "Isolation Forest", "trees", "anomaly", "isolation_forest.joblib"
    ),
    "isolation_forest_no_ttl": CatalogEntry(
        "Isolation Forest, no TTL", "trees", "anomaly", "isolation_forest_no_ttl.joblib"
    ),
    "lstm_autoencoder": CatalogEntry(
        "LSTM Autoencoder",
        "deep_learning",
        "anomaly",
        "lstm_autoencoder.pt",
        "deep_learning",
        "windows",
    ),
    "lstm_autoencoder_no_ttl": CatalogEntry(
        "LSTM Autoencoder, no TTL",
        "deep_learning",
        "anomaly",
        "lstm_autoencoder_no_ttl.pt",
        "deep_learning",
        "windows",
    ),
}
REPORTS = (
    "classical_ml",
    "deep_learning",
    "host_check",
    "forecasting",
    "explainability",
)


class ReportMissingError(RuntimeError):
    """An evaluation report is not available."""


@dataclass
class ModelStore:
    models_dir: Path
    roles: dict[str, str]
    reports: dict[str, dict] = field(default_factory=dict)
    loaded: dict[str, dict] = field(default_factory=dict)

    def report(self, name: str) -> dict:
        if name not in self.reports:
            raise ReportMissingError(f"Evaluation report '{name}.json' is missing.")
        return self.reports[name]

    def result(self, name: str) -> dict:
        """Return a model's evaluation, as written by its training script."""
        results = self.report(CATALOG[name].report)["results"]
        if name not in results:
            raise ReportMissingError(f"No evaluation of '{name}' has been recorded.")
        return results[name]

    def file_available(self, name: str) -> bool:
        return (self.models_dir / CATALOG[name].file).is_file()

    def matches_report(self, name: str) -> bool | None:
        """Tell whether a loaded model is the one its report describes.

        Retraining changes the alert threshold, so a different threshold means the
        file and the published scores come from different training runs.
        """
        if name not in self.loaded or CATALOG[name].report not in self.reports:
            return None
        reported = self.result(name)["test"]["detection"]["threshold"]
        actual = self.loaded[name]["threshold"]
        return reported is not None and math.isclose(reported, actual, rel_tol=1e-6)


def load_store(settings: Settings) -> ModelStore:
    """Read every report, and the models that the API serves.

    A missing file is logged rather than fatal, so CSV endpoints work without any
    trained model. A damaged file does stop startup.
    """
    store = ModelStore(
        models_dir=settings.data_dir / "models",
        roles={
            settings.detector_model: "detector",
            settings.anomaly_model: "anomaly_detector",
        },
    )
    for name in REPORTS:
        path = settings.reports_dir / f"{name}.json"
        if path.is_file():
            store.reports[name] = json.loads(path.read_text(encoding="utf-8"))
        else:
            logger.warning("Evaluation report not found: %s.json", name)

    dataset = settings.reports_dir.parent / "data" / "unsw_nb15_splits.json"
    if dataset.is_file():
        store.reports["dataset"] = json.loads(dataset.read_text(encoding="utf-8"))

    for name, role in store.roles.items():
        if not store.file_available(name):
            logger.warning("No trained file for %s '%s'", role, name)
            continue
        store.loaded[name] = joblib.load(store.models_dir / CATALOG[name].file)
        if store.matches_report(name) is False:
            logger.warning("Model '%s' does not match its evaluation report", name)
        logger.info("Loaded %s '%s'", role, name)
    return store
