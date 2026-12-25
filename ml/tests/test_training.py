import numpy as np
import pandas as pd
import pytest

from ml.data.schema import NORMAL
from ml.evaluation.metrics import (
    classification_metrics,
    detection_metrics,
    probability_metrics,
    threshold_for_fpr,
)
from ml.features.preprocess import (
    CATEGORICAL_FEATURES,
    FEATURES,
    NUMERIC_FEATURES,
    TTL_FEATURES,
)
from ml.training.dataset import load_training_sample
from ml.training.train_classical import (
    ISOLATION_FOREST,
    feature_columns,
    run_classifier,
    run_isolation_forest,
)
from ml.training.tune_xgboost import best_candidate


def synthetic_flows(rows=600, seed=0):
    """Synthetic flows where attacks simply have longer durations."""
    random = np.random.default_rng(seed)
    frame = pd.DataFrame(
        random.random((rows, len(FEATURES))).astype("float32"), columns=FEATURES
    )
    for column in CATEGORICAL_FEATURES:
        frame[column] = "tcp"
    frame["label"] = (np.arange(rows) % 5 == 0).astype("int8")
    frame["category"] = np.where(frame["label"] == 1, "DoS", NORMAL)
    frame["dur"] += frame["label"] * 10
    frame["weight"] = 1.0
    return frame


def test_threshold_respects_false_alarm_budget():
    labels = np.array([0] * 100 + [1] * 10)
    scores = np.concatenate([np.linspace(0, 1, 100), np.full(10, 0.995)])
    threshold = threshold_for_fpr(labels, scores, 0.01)
    result = detection_metrics(labels, scores, threshold)
    assert result["false_positive_rate"] <= 0.01
    assert result["recall"] == 1


def test_detection_metrics_by_hand():
    result = detection_metrics(
        np.array([0, 0, 1, 1]), np.array([0.1, 0.9, 0.8, 0.2]), 0.5
    )
    assert (result["precision"], result["recall"]) == (0.5, 0.5)
    assert (result["false_positives"], result["false_negatives"]) == (1, 1)


def test_never_alerting_is_reported_as_valid_json():
    labels, scores = np.array([0, 1]), np.array([0.0, 0.0])
    result = detection_metrics(labels, scores, threshold_for_fpr(labels, scores, 0.01))
    assert result["threshold"] is None
    assert result["recall"] == 0


def test_accuracy_hides_a_useless_model():
    actual = np.array([NORMAL] * 95 + ["DoS"] * 5, dtype=object)
    predicted = np.array([NORMAL] * 100, dtype=object)
    result = classification_metrics(actual, predicted, ["DoS", NORMAL])
    assert result["accuracy"] == 0.95
    assert result["macro_f1"] < 0.5


def test_probability_metrics_by_hand():
    actual = np.array(["DoS", NORMAL, NORMAL, NORMAL], dtype=object)
    # Always 90% sure of "normal", but right only 3 times in 4.
    probabilities = np.array([[0.1, 0.9]] * 4)
    result = probability_metrics(actual, probabilities, ["DoS", NORMAL])
    assert result["calibration_error"] == pytest.approx(0.15)
    assert result["mean_confidence_when_wrong"] == pytest.approx(0.9)
    expected = -(np.log(0.1) + 3 * np.log(0.9)) / 4
    assert result["log_loss"] == pytest.approx(expected)


def test_log_loss_punishes_overconfident_mistakes():
    actual = np.array([NORMAL, NORMAL], dtype=object)
    modest = np.array([[0.6, 0.4], [0.1, 0.9]])
    extreme = np.array([[1.0, 0.0], [0.0, 1.0]])
    classes = ["DoS", NORMAL]
    assert (
        probability_metrics(actual, extreme, classes)["log_loss"]
        > probability_metrics(actual, modest, classes)["log_loss"]
    )


def test_tuning_picks_lowest_average_log_loss():
    results = {
        "good_once": {"a": {"log_loss": 0.1}, "b": {"log_loss": 0.9}},
        "good_overall": {"a": {"log_loss": 0.2}, "b": {"log_loss": 0.2}},
    }
    assert best_candidate(results) == "good_overall"


def test_sample_keeps_attacks_and_restores_normal_weight(tmp_path):
    path = tmp_path / "train.parquet"
    synthetic_flows().drop(columns="weight").to_parquet(path)
    sample = load_training_sample(path, normal_rows=100, seed=1)
    assert (sample["category"] == "DoS").sum() == 120
    normal = sample[sample["category"] == NORMAL]
    assert len(normal) == 100
    assert normal["weight"].sum() == pytest.approx(480)


def test_ttl_ablation_removes_only_ttl():
    assert set(feature_columns(True)) - set(feature_columns(False)) == set(TTL_FEATURES)


@pytest.mark.parametrize("name", ["random_forest", "xgboost"])
def test_classifiers_learn_and_accept_unseen_text(name):
    train, held_out = synthetic_flows(), synthetic_flows(seed=1)
    held_out["proto"] = "never-seen"
    _, _, result = run_classifier(
        name, True, train, held_out, held_out, ["DoS", NORMAL]
    )
    assert result["test"]["detection"]["recall"] > 0.95


def test_isolation_forest_scores_attacks_as_more_unusual(monkeypatch):
    monkeypatch.setitem(ISOLATION_FOREST, "max_samples", 256)
    train, held_out = synthetic_flows(), synthetic_flows(seed=1)
    # Unlike a classifier, this model gets no labels to tell it which feature
    # matters, so the attack must look unusual in several of them.
    shifted = NUMERIC_FEATURES[:10]
    held_out.loc[held_out["label"] == 1, shifted] += 10
    _, _, result = run_isolation_forest(True, train, held_out, held_out)
    assert result["test"]["detection"]["roc_auc"] > 0.7
