"""Metrics for attack classification and attack/normal detection."""

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
    roc_curve,
)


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
