"""Turn flows into attack verdicts and explanations with the loaded detector."""

import numpy as np
import pandas as pd
from ml.data.schema import NORMAL
from ml.explain.explainer import FlowExplainer
from ml.features.preprocess import clean_features
from pydantic import BaseModel

from app.schemas.predictions import Prediction


class MissingFeaturesError(ValueError):
    """The detector needs features that the request left out."""


class ExplanationUnavailableError(RuntimeError):
    """The configured detector has no exact SHAP explainer."""


class FlowModel:
    """What every model that judges single flows has in common."""

    def __init__(self, name: str, saved: dict):
        self.name = name
        self.pipeline = saved["pipeline"]
        self.threshold: float = saved["threshold"]
        self.features: list[str] = saved["features"]

    def prepare(self, flows: list[BaseModel]) -> pd.DataFrame:
        """Clean flows with the same code that prepared the training data."""
        frame = pd.DataFrame([flow.model_dump() for flow in flows])
        # Only TTL features may be left out, and only if this model ignores them.
        missing = [name for name in self.features if frame[name].isna().any()]
        if missing:
            raise MissingFeaturesError(
                f"Model '{self.name}' also needs: {', '.join(missing)}."
            )
        return clean_features(frame)[self.features]


class Detector(FlowModel):
    def __init__(self, name: str, saved: dict):
        super().__init__(name, saved)
        self.classes: list[str] = saved["classes"]
        self.explainer = FlowExplainer(saved) if name.startswith("xgboost") else None

    def predict(self, frame: pd.DataFrame) -> list[Prediction]:
        probabilities = self.pipeline.predict_proba(frame)
        normal = self.classes.index(NORMAL)
        # Same arithmetic as in training, where the threshold was chosen.
        attack = 1 - probabilities[:, normal]
        attack_only = probabilities.copy()
        attack_only[:, normal] = -1
        likely_type = attack_only.argmax(axis=1)
        return [
            Prediction(
                is_attack=bool(attack[row] >= self.threshold),
                attack_type=(
                    self.classes[likely_type[row]]
                    if attack[row] >= self.threshold
                    else None
                ),
                attack_probability=float(np.clip(attack[row], 0, 1)),
                class_probabilities=dict(
                    zip(self.classes, probabilities[row].tolist(), strict=True)
                ),
            )
            for row in range(len(frame))
        ]

    def explain(self, frame: pd.DataFrame, verdict: Prediction, top: int) -> dict:
        """Explain the verdict that was returned, for a single flow."""
        if self.explainer is None:
            raise ExplanationUnavailableError(
                f"Explanations need an XGBoost detector, not '{self.name}'."
            )
        target = verdict.attack_type or NORMAL
        return self.explainer.explain(frame, top, targets=[target])[0]
