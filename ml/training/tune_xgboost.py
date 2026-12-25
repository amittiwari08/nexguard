"""Compare XGBoost settings that limit overconfidence, on validation data only.

Run from the repository root: python -m ml.training.tune_xgboost

Test data is never loaded here, so its results stay an honest final check.
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost
from sklearn.metrics import average_precision_score, f1_score

from ml.data.prepare import processed_dir
from ml.data.schema import NORMAL
from ml.evaluation.metrics import probability_metrics
from ml.training.dataset import load_training_sample
from ml.training.train_classical import (
    JOBS,
    NORMAL_ROWS,
    SEED,
    XGBOOST,
    feature_columns,
    tree_pipeline,
)

REPORT = Path(__file__).parents[2] / "docs" / "experiments" / "xgboost_tuning.json"
BASE = {
    key: value
    for key, value in XGBOOST.items()
    if key not in ("max_delta_step", "min_child_weight")
}
CANDIDATES = {
    "original": {},
    "max_delta_step=1": {"max_delta_step": 1},
    "max_delta_step=0.5": {"max_delta_step": 0.5},
    "min_child_weight=10": {"min_child_weight": 10},
    "max_delta_step=1, min_child_weight=10": {
        "max_delta_step": 1,
        "min_child_weight": 10,
    },
}


def load_matrices(folder: Path, use_ttl: bool) -> tuple:
    """Encode once into XGBoost's compact binned form, then drop the originals.

    Every candidate reuses the result, which keeps memory use low.
    """
    columns = feature_columns(use_ttl)
    train = load_training_sample(folder / "train.parquet", NORMAL_ROWS, SEED)
    classes = sorted(train["category"].unique())
    codes = pd.Categorical(train["category"], categories=classes).codes
    encoder = tree_pipeline(None, use_ttl)["encode"]
    weight = train["weight"].to_numpy()
    encoded = encoder.fit_transform(train[columns])
    del train
    training = xgboost.QuantileDMatrix(encoded, codes, weight=weight, nthread=JOBS)
    del encoded
    validation = pd.read_parquet(
        folder / "validation.parquet", columns=[*columns, "category"]
    )
    held_out = xgboost.DMatrix(encoder.transform(validation[columns]), nthread=JOBS)
    return training, held_out, validation["category"].to_numpy(dtype=object), classes


def score_candidate(settings, training, held_out, actual, classes) -> dict:
    parameters = {**BASE, **settings}
    rounds = parameters.pop("n_estimators")
    parameters |= {
        "objective": "multi:softprob",
        "num_class": len(classes),
        "nthread": JOBS,
        "seed": SEED,
    }
    started = time.perf_counter()
    booster = xgboost.train(parameters, training, rounds)
    seconds = time.perf_counter() - started

    raw = booster.predict(held_out, output_margin=True)
    probabilities = booster.predict(held_out)
    attack_score = 1 - probabilities[:, classes.index(NORMAL)]
    predicted = np.asarray(classes, dtype=object)[probabilities.argmax(axis=1)]
    return {
        **probability_metrics(actual, probabilities, classes),
        "largest_raw_score": float(np.abs(raw).max()),
        "pr_auc": float(average_precision_score(actual != NORMAL, attack_score)),
        "macro_f1": float(
            f1_score(
                actual, predicted, labels=classes, average="macro", zero_division=0
            )
        ),
        "train_seconds": round(seconds, 1),
    }


def best_candidate(results: dict[str, dict[str, dict]]) -> str:
    """Pick the lowest log loss averaged over the models with and without TTL."""
    return min(
        results,
        key=lambda name: np.mean([run["log_loss"] for run in results[name].values()]),
    )


def main() -> None:
    results = {name: {} for name in CANDIDATES}
    for key, use_ttl in (("xgboost", True), ("xgboost_no_ttl", False)):
        matrices = load_matrices(processed_dir(), use_ttl)
        for name, settings in CANDIDATES.items():
            run = score_candidate(settings, *matrices)
            results[name][key] = run
            shown = {metric: round(value, 4) for metric, value in run.items()}
            print(f"{name:38} {key:15} {shown}", flush=True)

    report = {
        "split": "validation",
        "seed": SEED,
        "threads": JOBS,
        "base_parameters": BASE,
        "selection_rule": "lowest mean log loss over both feature sets",
        "candidates": CANDIDATES,
        "results": results,
        "chosen": best_candidate(results),
    }
    print("chosen:", report["chosen"])
    text = json.dumps(report, indent=2, allow_nan=False)
    REPORT.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
