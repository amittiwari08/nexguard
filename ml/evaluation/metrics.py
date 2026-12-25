"""Metrics for attack classification and attack/normal detection."""

import time
from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
    roc_curve,
)

from ml.data.schema import NORMAL


def threshold_for_fpr(labels: np.ndarray, scores: np.ndarray, max_fpr: float) -> float:
    """Return the alert threshold with the best recall within a false-alarm budget."""
    fpr, _, thresholds = roc_curve(labels, scores, drop_intermediate=False)
    # The curve runs from strict to lenient, so the last allowed point is best.
    # Its first threshold is infinity: "never alert".
    return float(thresholds[fpr <= max_fpr][-1])


def detection_metrics(
    labels: np.ndarray, scores: np.ndarray, threshold: float
) -> dict[str, float | int | None]:
    """Attack-versus-normal metrics; scores must be higher for attacks."""
    tn, fp, fn, tp = confusion_matrix(
        labels, scores >= threshold, labels=[0, 1]
    ).ravel()
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        # Infinity means "never alert" and is not valid JSON.
        "threshold": threshold if np.isfinite(threshold) else None,
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(2 * tp / (2 * tp + fp + fn)) if tp else 0.0,
        "false_positive_rate": float(fp / (fp + tn)),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "pr_auc": float(average_precision_score(labels, scores)),
    }


def classification_metrics(
    actual: np.ndarray, predicted: np.ndarray, classes: list[str]
) -> dict:
    """Per-class and averaged metrics over every attack category."""
    report = classification_report(
        actual, predicted, labels=classes, output_dict=True, zero_division=0
    )
    return {
        "accuracy": float(np.mean(actual == predicted)),
        "macro_f1": report["macro avg"]["f1-score"],
        "weighted_f1": report["weighted avg"]["f1-score"],
        "per_class": {name: report[name] for name in classes},
        "confusion_matrix": {
            "classes": classes,
            "rows_actual_columns_predicted": confusion_matrix(
                actual, predicted, labels=classes
            ).tolist(),
        },
    }


def probability_metrics(
    actual: np.ndarray, probabilities: np.ndarray, classes: list[str], bins: int = 10
) -> dict[str, float]:
    """Measure whether probabilities can be believed; lower is better for each.

    Log loss punishes confident mistakes. Calibration error is the average gap
    between the model's confidence and how often it is right at that confidence.
    """
    # Clip so that one completely certain mistake cannot make the loss infinite.
    clipped = np.clip(probabilities.astype("float64"), 1e-15, 1)
    positions = pd.Index(classes).get_indexer(actual)
    of_actual = clipped[np.arange(len(actual)), positions]

    confidence = probabilities.max(axis=1).astype("float64")
    correct = probabilities.argmax(axis=1) == positions
    bin_of = np.minimum((confidence * bins).astype(int), bins - 1)
    # Per bin: |sum of confidence - number correct|, then averaged over all rows.
    gaps = np.bincount(bin_of, confidence - correct, minlength=bins)
    wrong = ~correct
    return {
        "log_loss": float(-np.log(of_actual).mean()),
        "calibration_error": float(np.abs(gaps).sum() / len(actual)),
        "mean_confidence_when_wrong": (
            float(confidence[wrong].mean()) if wrong.any() else 0.0
        ),
    }


def evaluate_classifier(
    predict: Callable[[pd.DataFrame], np.ndarray],
    validation: pd.DataFrame,
    test: pd.DataFrame,
    classes: list[str],
    max_fpr: float,
) -> tuple[float, dict]:
    """Choose the alert threshold on validation, then score both splits with it."""
    normal = classes.index(NORMAL)
    threshold, result = None, {}
    for split_name, split in (("validation", validation), ("test", test)):
        started = time.perf_counter()
        probabilities = predict(split)
        elapsed = time.perf_counter() - started
        attack_score = 1 - probabilities[:, normal]
        if threshold is None:
            threshold = threshold_for_fpr(split["label"], attack_score, max_fpr)
        predicted = np.asarray(classes)[probabilities.argmax(axis=1)]
        result[split_name] = {
            "detection": detection_metrics(split["label"], attack_score, threshold),
            "classification": classification_metrics(
                split["category"].to_numpy(dtype=object), predicted, classes
            ),
            "probabilities": probability_metrics(
                split["category"].to_numpy(dtype=object), probabilities, classes
            ),
            "microseconds_per_flow": round(elapsed / len(split) * 1e6, 2),
        }
    return threshold, result
