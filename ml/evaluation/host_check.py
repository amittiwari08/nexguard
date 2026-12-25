"""Check whether models detect attacks or merely the lab's attacker machines.

Run from the repository root, after training: python -m ml.evaluation.host_check

All attacks in UNSW-NB15 come from four hosts, which also send normal traffic.
A model that has learned "this looks like an attacker's machine" will raise far
more false alarms on those hosts' normal flows than on everyone else's.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch

from ml.data.paths import data_dir
from ml.data.prepare import processed_dir
from ml.data.schema import NORMAL
from ml.features.sequences import host_windows
from ml.training.networks import FlowANN, FlowCNN, LSTMAutoencoder
from ml.training.train_deep import in_batches

REPORT = Path(__file__).parents[2] / "docs" / "experiments" / "host_check.json"
ATTACKER_PREFIX = "175.45.176."
# Saved next to the detectors, but these do not score flows for attacks.
NOT_DETECTORS = {"majority_baseline", "forecasting"}


def false_alarms_by_host(
    alerts: np.ndarray, labels: np.ndarray, sources: pd.Series
) -> dict[str, float | int]:
    """Compare false-alarm rates on normal flows of attacker and other hosts."""
    normal = labels == 0
    attacker = sources.str.startswith(ATTACKER_PREFIX).to_numpy(dtype=bool)
    return {
        "recall": round(float(alerts[~normal].mean()), 4),
        "attacker_hosts_normal_flows": int((normal & attacker).sum()),
        "attacker_hosts_false_alarm_rate": round(
            float(alerts[normal & attacker].mean()), 4
        ),
        "other_hosts_false_alarm_rate": round(
            float(alerts[normal & ~attacker].mean()), 4
        ),
    }


def attack_scores(path: Path, test: pd.DataFrame) -> tuple[np.ndarray, float]:
    """Score flows with a saved scikit-learn or PyTorch flow classifier."""
    saved = joblib.load(path)
    inputs = test[saved["features"]]
    if "pipeline" in saved:
        if path.stem.startswith("isolation_forest"):
            return -saved["pipeline"].score_samples(inputs), saved["threshold"]
        probabilities = saved["pipeline"].predict_proba(inputs)
    else:
        name = path.name.split(".")[0]
        network = {"ann": FlowANN, "cnn": FlowCNN}[name]
        model = network(saved["inputs"], len(saved["classes"]))
        model.load_state_dict(torch.load(path.with_name(f"{name}.pt")))
        x = torch.from_numpy(saved["encoder"].transform(inputs).astype("float32"))
        probabilities = in_batches(model, x, lambda m, part: m(part).softmax(1))
    return 1 - probabilities[:, saved["classes"].index(NORMAL)], saved["threshold"]


def check_autoencoder(path: Path, test: pd.DataFrame) -> dict[str, float | int]:
    """Same check on windows, building the normal ones from normal flows only."""
    saved = joblib.load(path)
    model = LSTMAutoencoder(saved["inputs"])
    model.load_state_dict(
        torch.load(path.with_name(path.name.replace(".meta.joblib", ".pt")))
    )

    def flagged(flows: pd.DataFrame, max_span: int) -> tuple[np.ndarray, np.ndarray]:
        flows = flows.reset_index(drop=True)
        windows = host_windows(flows, saved["length"], max_span)
        x = saved["encoder"].transform(flows.iloc[windows.ravel()][saved["features"]])
        x = torch.from_numpy(np.clip(x, -10, 10).astype("float32"))
        x = x.reshape(len(windows), saved["length"], -1)
        errors = in_batches(model, x, lambda m, p: ((m(p) - p) ** 2).mean((1, 2)))
        has_attack = flows["label"].to_numpy()[windows].any(axis=1)
        return errors >= saved["threshold"], has_attack

    attacker = test["source"].str.startswith(ATTACKER_PREFIX)
    normal = test["label"] == 0
    everything, has_attack = flagged(test, saved["max_span_seconds"])
    # Attackers' normal flows are sparse, so allow their windows a longer span.
    attacker_alerts, _ = flagged(test[attacker & normal], 3600)
    other_alerts, _ = flagged(test[~attacker], saved["max_span_seconds"])
    return {
        "recall": round(float(everything[has_attack].mean()), 4),
        "attacker_hosts_normal_windows": len(attacker_alerts),
        "attacker_hosts_false_alarm_rate": round(float(attacker_alerts.mean()), 4),
        "other_hosts_false_alarm_rate": round(float(other_alerts.mean()), 4),
    }


def main() -> None:
    test = pd.read_parquet(processed_dir() / "test.parquet")
    labels = test["label"].to_numpy()
    report = {}
    for path in sorted((data_dir() / "models").glob("*.joblib")):
        name = path.name.split(".")[0]
        if name in NOT_DETECTORS:
            continue
        if name.startswith("lstm_autoencoder"):
            report[name] = check_autoencoder(path, test)
        else:
            scores, threshold = attack_scores(path, test)
            alerts = scores >= threshold
            report[name] = false_alarms_by_host(alerts, labels, test["source"])
        print(f"{name:26} {report[name]}", flush=True)
    text = json.dumps(report, indent=2, allow_nan=False)
    REPORT.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
