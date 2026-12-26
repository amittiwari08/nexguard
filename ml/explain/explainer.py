"""Explain XGBoost predictions with exact SHAP values (TreeSHAP)."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import xgboost

from ml.features.preprocess import CATEGORICAL_FEATURES


def original_feature(encoded_name: str) -> str:
    """Map "numeric__sttl" to "sttl" and "text__proto_udp" to "proto"."""
    kind, name = encoded_name.split("__", 1)
    if kind == "numeric":
        return name
    return next(c for c in CATEGORICAL_FEATURES if name.startswith(f"{c}_"))


@dataclass
class Contributions:
    """SHAP values of shape (flows, classes, features), with one base per class.

    For every flow and class, base + sum of contributions = the model's raw score
    before softmax. Positive values raise the class score; negative ones lower it.
    """

    values: np.ndarray
    base: np.ndarray
    probabilities: np.ndarray
    features: list[str]


class FlowExplainer:
    def __init__(self, saved: dict):
        self.pipeline = saved["pipeline"]
        self.classes: list[str] = saved["classes"]
        self.features: list[str] = saved["features"]
        encoded = self.pipeline["encode"].get_feature_names_out()
        owners = [original_feature(name) for name in encoded]
        # SHAP values add up, so summing one-hot columns gives the exact total
        # for the original text feature.
        self._grouping = np.array(
            [[owner == feature for feature in self.features] for owner in owners],
            dtype="float32",
        )

    def contributions(self, flows: pd.DataFrame) -> Contributions:
        encoded = self.pipeline["encode"].transform(flows[self.features])
        booster = self.pipeline["model"].get_booster()
        raw = booster.predict(
            xgboost.DMatrix(encoded), pred_contribs=True, strict_shape=True
        )
        return Contributions(
            values=raw[:, :, :-1] @ self._grouping,
            base=raw[:, :, -1],
            probabilities=self.pipeline["model"].predict_proba(encoded),
            features=self.features,
        )

    def explain(
        self, flows: pd.DataFrame, top: int = 5, targets: list[str] | None = None
    ) -> list[dict]:
        """Describe each prediction by its most influential features.

        Explains the most probable class of each flow, unless targets names others.
        """
        result = self.contributions(flows)
        chosen_classes = (
            result.probabilities.argmax(axis=1)
            if targets is None
            else [self.classes.index(target) for target in targets]
        )
        explanations = []
        for row, chosen in enumerate(chosen_classes):
            values = result.values[row, chosen]
            strongest = np.argsort(-np.abs(values))[:top]
            explanations.append(
                {
                    "predicted_class": self.classes[chosen],
                    "probability": float(result.probabilities[row, chosen]),
                    "base_score": float(result.base[row, chosen]),
                    "raw_score": float(result.base[row, chosen] + values.sum()),
                    "contributions": [
                        {
                            "feature": self.features[i],
                            "value": _plain(flows.iloc[row][self.features[i]]),
                            "shap": float(values[i]),
                        }
                        for i in strongest
                    ],
                }
            )
        return explanations


def _plain(value) -> str | float:
    return value if isinstance(value, str) else float(value)
