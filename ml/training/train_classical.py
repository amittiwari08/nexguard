"""Train and compare the traditional models on UNSW-NB15.

Run from the repository root: python -m ml.training.train_classical

Settings and alert thresholds use validation data only. Test data is scored once
per model, for reporting.
"""

import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ml.data.paths import data_dir
from ml.data.prepare import processed_dir
from ml.data.schema import NORMAL
from ml.evaluation.metrics import (
    classification_metrics,
    detection_metrics,
    threshold_for_fpr,
)
from ml.features.preprocess import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    TTL_FEATURES,
)
from ml.training.dataset import load_split, load_training_sample

REPORT = Path(__file__).parents[2] / "docs" / "experiments" / "classical_ml.json"
SEED = 42
NORMAL_ROWS = 250_000
MAX_FPR = 0.01
JOBS = 6

RANDOM_FOREST = {
    "n_estimators": 100,
    "max_depth": 20,
    "min_samples_leaf": 5,
    "max_features": "sqrt",
}
XGBOOST = {
    "n_estimators": 150,
    "max_depth": 7,
    "learning_rate": 0.15,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "tree_method": "hist",
}
ISOLATION_FOREST = {"n_estimators": 200, "max_samples": 4096}


def feature_columns(use_ttl: bool) -> list[str]:
    columns = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    return columns if use_ttl else [c for c in columns if c not in TTL_FEATURES]


def tree_pipeline(model, use_ttl: bool) -> Pipeline:
    """One-hot encode text and pass numbers through; trees need no scaling."""
    numeric = [c for c in feature_columns(use_ttl) if c not in CATEGORICAL_FEATURES]
    encoder = OneHotEncoder(
        handle_unknown="infrequent_if_exist",
        min_frequency=500,
        sparse_output=False,
        dtype=np.float32,
    )
    encode = ColumnTransformer(
        [("numeric", "passthrough", numeric), ("text", encoder, CATEGORICAL_FEATURES)]
    )
    return Pipeline([("encode", encode), ("model", model)])


def build_classifier(name: str):
    if name == "majority_baseline":
        return DummyClassifier(strategy="most_frequent")
    if name == "random_forest":
        return RandomForestClassifier(**RANDOM_FOREST, n_jobs=JOBS, random_state=SEED)
    return xgboost.XGBClassifier(**XGBOOST, n_jobs=JOBS, random_state=SEED)


def top_features(pipeline: Pipeline, count: int = 10) -> dict[str, float]:
    importance = getattr(pipeline["model"], "feature_importances_", None)
    if importance is None:
        return {}
    names = pipeline["encode"].get_feature_names_out()
    ranked = pd.Series(importance, index=names).nlargest(count)
    return {name: round(float(value), 4) for name, value in ranked.items()}


def run_classifier(name, use_ttl, train, validation, test, classes) -> tuple:
    columns = feature_columns(use_ttl)
    codes = pd.Categorical(train["category"], categories=classes).codes
    pipeline = tree_pipeline(build_classifier(name), use_ttl)
    started = time.perf_counter()
    pipeline.fit(train[columns], codes, model__sample_weight=train["weight"])
    result = {"train_seconds": round(time.perf_counter() - started, 1)}

    normal = classes.index(NORMAL)
    threshold = None
    for split_name, split in (("validation", validation), ("test", test)):
        started = time.perf_counter()
        probabilities = pipeline.predict_proba(split[columns])
        elapsed = time.perf_counter() - started
        attack_score = 1 - probabilities[:, normal]
        if threshold is None:
            threshold = threshold_for_fpr(split["label"], attack_score, MAX_FPR)
        predicted = np.asarray(classes)[probabilities.argmax(axis=1)]
        result[split_name] = {
            "detection": detection_metrics(split["label"], attack_score, threshold),
            "classification": classification_metrics(
                split["category"].to_numpy(dtype=object), predicted, classes
            ),
            "microseconds_per_flow": round(elapsed / len(split) * 1e6, 2),
        }
    result["top_features"] = top_features(pipeline)
    return pipeline, threshold, result


def run_isolation_forest(use_ttl, train, validation, test) -> tuple:
    """Fit on normal flows only, so attacks stay unseen until evaluation."""
    columns = feature_columns(use_ttl)
    model = IsolationForest(**ISOLATION_FOREST, n_jobs=JOBS, random_state=SEED)
    pipeline = tree_pipeline(model, use_ttl)
    started = time.perf_counter()
    pipeline.fit(train.loc[train["category"] == NORMAL, columns])
    result = {"train_seconds": round(time.perf_counter() - started, 1)}

    threshold = None
    for split_name, split in (("validation", validation), ("test", test)):
        # score_samples is lower for unusual rows, so negate it.
        score = -pipeline.score_samples(split[columns])
        if threshold is None:
            threshold = threshold_for_fpr(split["label"], score, MAX_FPR)
        caught = pd.Series(score >= threshold, index=split.index)
        result[split_name] = {
            "detection": detection_metrics(split["label"], score, threshold),
            "flagged_share_by_category": {
                name: round(float(share), 4)
                for name, share in caught.groupby(split["category"]).mean().items()
            },
        }
    return pipeline, threshold, result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normal-rows", type=int, default=NORMAL_ROWS)
    args = parser.parse_args()

    folder = processed_dir()
    train = load_training_sample(folder / "train.parquet", args.normal_rows, SEED)
    validation = load_split(folder / "validation.parquet")
    test = load_split(folder / "test.parquet")
    classes = sorted(train["category"].unique())
    models = data_dir() / "models"
    models.mkdir(parents=True, exist_ok=True)

    report = {
        "seed": SEED,
        "train_rows": len(train),
        "normal_rows_sampled": int((train["category"] == NORMAL).sum()),
        "max_false_positive_rate": MAX_FPR,
        "versions": {
            "scikit-learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
        },
        "parameters": {
            "random_forest": RANDOM_FOREST,
            "xgboost": XGBOOST,
            "isolation_forest": ISOLATION_FOREST,
        },
        "results": {},
    }
    runs = [
        ("majority_baseline", True),
        ("random_forest", True),
        ("random_forest", False),
        ("xgboost", True),
        ("xgboost", False),
        ("isolation_forest", True),
        ("isolation_forest", False),
    ]
    for name, use_ttl in runs:
        key = name if use_ttl else f"{name}_no_ttl"
        if name == "isolation_forest":
            fitted = run_isolation_forest(use_ttl, train, validation, test)
        else:
            fitted = run_classifier(name, use_ttl, train, validation, test, classes)
        pipeline, threshold, result = fitted
        report["results"][key] = result
        joblib.dump(
            {
                "pipeline": pipeline,
                "classes": classes,
                "threshold": threshold,
                "features": feature_columns(use_ttl),
            },
            models / f"{key}.joblib",
            compress=3,
        )
        found = result["test"]["detection"]
        macro = result["test"].get("classification", {}).get("macro_f1", float("nan"))
        print(
            f"{key:26} fit={result['train_seconds']:6.1f}s "
            f"recall={found['recall']:.4f} precision={found['precision']:.4f} "
            f"fpr={found['false_positive_rate']:.4f} pr_auc={found['pr_auc']:.4f} "
            f"macro_f1={macro:.4f}",
            flush=True,
        )

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
