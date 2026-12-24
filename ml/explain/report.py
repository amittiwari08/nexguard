"""Summarise what drives the XGBoost model without TTL features.

Run from the repository root, after training: python -m ml.explain.report
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ml.data.paths import data_dir
from ml.data.prepare import processed_dir
from ml.data.schema import NORMAL
from ml.evaluation.host_check import ATTACKER_PREFIX
from ml.explain.explainer import FlowExplainer

REPORT = Path(__file__).parents[2] / "docs" / "experiments" / "explainability.json"
MODEL = "xgboost_no_ttl"
FLOWS_PER_GROUP = 500
SEED = 42


def ranked(values: np.ndarray, features: list[str], top: int = 8) -> dict[str, float]:
    """Return the features with the largest absolute values, keeping signs."""
    series = pd.Series(values, index=features)
    strongest = series.abs().nlargest(top).index
    return {name: round(float(series[name]), 3) for name in strongest}


def main() -> None:
    explainer = FlowExplainer(joblib.load(data_dir() / "models" / f"{MODEL}.joblib"))
    test = pd.read_parquet(processed_dir() / "test.parquet")
    report = {"model": MODEL, "flows_per_group": FLOWS_PER_GROUP}

    def sample(rows: pd.DataFrame) -> pd.DataFrame:
        return rows.sample(min(FLOWS_PER_GROUP, len(rows)), random_state=SEED)

    # Mean absolute SHAP: how much each feature moves a class's score.
    report["mean_absolute_shap_by_class"] = {}
    for position, name in enumerate(explainer.classes):
        result = explainer.contributions(sample(test[test["category"] == name]))
        report["mean_absolute_shap_by_class"][name] = ranked(
            np.abs(result.values[:, position]).mean(axis=0), explainer.features
        )

    # Why do attacker machines' normal flows look less normal than others'?
    normal = test[test["category"] == NORMAL]
    attacker = normal["source"].str.startswith(ATTACKER_PREFIX)
    position = explainer.classes.index(NORMAL)
    means = [
        explainer.contributions(sample(rows)).values[:, position].mean(axis=0)
        for rows in (normal[attacker], normal[~attacker])
    ]
    report["normal_score_gap_attacker_minus_other_hosts"] = ranked(
        means[0] - means[1], explainer.features
    )

    examples = pd.concat(
        [test[test["category"] == name].head(1) for name in ("Generic", "Fuzzers")]
    )
    report["examples"] = [
        {"actual_class": actual} | explanation
        for actual, explanation in zip(
            examples["category"], explainer.explain(examples), strict=True
        )
    ]
    text = json.dumps(report, indent=2, allow_nan=False)
    REPORT.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
