"""Train the neural networks on UNSW-NB15 (CPU is enough).

Run from the repository root:
    python -m ml.training.train_deep ann cnn lstm_autoencoder
"""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional

from ml.data.paths import data_dir
from ml.data.prepare import processed_dir
from ml.data.schema import NORMAL
from ml.evaluation.metrics import (
    detection_metrics,
    evaluate_classifier,
    threshold_for_fpr,
)
from ml.features.neural import neural_encoder
from ml.features.sequences import host_windows
from ml.training.dataset import (
    load_normal_windows,
    load_split,
    load_training_sample,
)
from ml.training.networks import FlowANN, FlowCNN, LSTMAutoencoder
from ml.training.torch_loop import fit
from ml.training.train_classical import MAX_FPR, NORMAL_ROWS, SEED, feature_columns

REPORT = Path(__file__).parents[2] / "docs" / "experiments" / "deep_learning.json"
CLASSIFIERS = {"ann": FlowANN, "cnn": FlowCNN}
CLASSIFIER_EPOCHS = {"ann": 15, "cnn": 8}
AUTOENCODER = {
    "length": 10,
    "max_span_seconds": 60,
    "train_windows": 20_000,
    "epochs": 12,
}


def in_batches(model: nn.Module, inputs: torch.Tensor, output) -> np.ndarray:
    model.eval()
    with torch.inference_mode():
        return np.concatenate(
            [output(model, part).numpy() for part in inputs.split(8192)]
        )


def save(name: str, model: nn.Module, **metadata) -> None:
    folder = data_dir() / "models"
    folder.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), folder / f"{name}.pt")
    joblib.dump(metadata, folder / f"{name}.meta.joblib", compress=3)


def run_classifier(name, train, validation, test, classes, epochs=None) -> dict:
    torch.manual_seed(SEED)
    columns = feature_columns(use_ttl=True)
    encoder = neural_encoder(columns).fit(train[columns])

    def encode(frame):
        return torch.from_numpy(encoder.transform(frame[columns]).astype("float32"))

    def targets(frame):
        codes = pd.Categorical(frame["category"], categories=classes).codes
        return torch.from_numpy(codes.astype("int64"))

    x_train, y_train = encode(train), targets(train)
    x_validation, y_validation = encode(validation), targets(validation)
    # Undo the down-sampling of normal flows, as for the tree models.
    class_weight = torch.ones(len(classes))
    class_weight[classes.index(NORMAL)] = float(
        train.loc[train["category"] == NORMAL, "weight"].iloc[0]
    )

    model = CLASSIFIERS[name](x_train.shape[1], len(classes))
    history = fit(
        model,
        lambda m, i: functional.cross_entropy(m(x_train[i]), y_train[i], class_weight),
        len(x_train),
        lambda m, i: functional.cross_entropy(m(x_validation[i]), y_validation[i]),
        len(x_validation),
        epochs=epochs or CLASSIFIER_EPOCHS[name],
    )
    threshold, scores = evaluate_classifier(
        lambda split: in_batches(model, encode(split), lambda m, x: m(x).softmax(1)),
        validation,
        test,
        classes,
        MAX_FPR,
    )
    save(
        name,
        model,
        encoder=encoder,
        classes=classes,
        threshold=threshold,
        features=columns,
        inputs=x_train.shape[1],
    )
    parameters = sum(p.numel() for p in model.parameters())
    return {"parameters": parameters, "training": history} | scores


def run_autoencoder(train, validation, test, use_ttl, settings=AUTOENCODER) -> dict:
    """Learn to rebuild normal sequences; badly rebuilt windows are anomalies.

    train must hold complete normal windows, as load_normal_windows returns.
    """
    torch.manual_seed(SEED)
    columns = feature_columns(use_ttl)
    length, span = settings["length"], settings["max_span_seconds"]

    encoder = neural_encoder(columns).fit(train[columns])

    def encode(frame, positions):
        flat = encoder.transform(frame.iloc[positions.ravel()][columns])
        # Clip so one extreme value cannot dominate the squared error.
        flat = np.clip(flat, -10, 10).astype("float32")
        return torch.from_numpy(flat).reshape(len(positions), length, -1)

    x_train = encode(train, np.arange(len(train)).reshape(-1, length))
    validation_windows = host_windows(validation, length, span)
    validation_label = validation["label"].to_numpy()[validation_windows].any(axis=1)
    x_validation = encode(validation, validation_windows)
    x_normal = x_validation[torch.from_numpy(~validation_label)]

    model = LSTMAutoencoder(x_train.shape[2])
    history = fit(
        model,
        lambda m, i: functional.mse_loss(m(x_train[i]), x_train[i]),
        len(x_train),
        lambda m, i: functional.mse_loss(m(x_normal[i]), x_normal[i]),
        len(x_normal),
        epochs=settings["epochs"],
        batch_size=256,
    )

    def errors(x):
        return in_batches(
            model, x, lambda m, part: ((m(part) - part) ** 2).mean((1, 2))
        )

    test_windows = host_windows(test, length, span)
    test_label = test["label"].to_numpy()[test_windows].any(axis=1)
    validation_errors = errors(x_validation)
    threshold = threshold_for_fpr(validation_label, validation_errors, MAX_FPR)
    test_errors = errors(encode(test, test_windows))

    name = "lstm_autoencoder" if use_ttl else "lstm_autoencoder_no_ttl"
    save(
        name,
        model,
        encoder=encoder,
        threshold=threshold,
        features=columns,
        inputs=x_train.shape[2],
        length=length,
        max_span_seconds=span,
    )
    result = {
        "training": history,
        "validation": {
            "windows": len(validation_label),
            "detection": detection_metrics(
                validation_label, validation_errors, threshold
            ),
        },
        "test": {
            "windows": len(test_label),
            "attack_window_share": round(float(test_label.mean()), 4),
            "detection": detection_metrics(test_label, test_errors, threshold),
        },
    }

    # Fair comparison: Isolation Forest on the same windows, scoring each window
    # by its most unusual flow.
    suffix = "" if use_ttl else "_no_ttl"
    forest_file = data_dir() / "models" / f"isolation_forest{suffix}.joblib"
    if forest_file.exists():
        forest = joblib.load(forest_file)["pipeline"]

        def forest_scores(frame, positions):
            return -forest.score_samples(frame[columns])[positions].min(axis=1)

        limit = threshold_for_fpr(
            validation_label, forest_scores(validation, validation_windows), MAX_FPR
        )
        result["isolation_forest_same_windows"] = detection_metrics(
            test_label, forest_scores(test, test_windows), limit
        )
    return result


def main() -> None:
    names = [*CLASSIFIERS, "lstm_autoencoder"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="+", choices=names)
    args = parser.parse_args()

    folder = processed_dir()
    validation = load_split(folder / "validation.parquet")
    test = load_split(folder / "test.parquet")
    report = json.loads(REPORT.read_text("utf-8")) if REPORT.exists() else {}
    report |= {"seed": SEED, "torch": torch.__version__, "autoencoder": AUTOENCODER}
    results = report.setdefault("results", {})

    for name in args.models:
        if name == "lstm_autoencoder":
            train = load_normal_windows(
                folder / "train.parquet",
                AUTOENCODER["length"],
                AUTOENCODER["max_span_seconds"],
                AUTOENCODER["train_windows"],
                SEED,
            )
            for use_ttl in (True, False):
                key = name if use_ttl else f"{name}_no_ttl"
                results[key] = run_autoencoder(train, validation, test, use_ttl)
                print(key, json.dumps(results[key]), flush=True)
        else:
            train = load_training_sample(folder / "train.parquet", NORMAL_ROWS, SEED)
            classes = sorted(train["category"].unique())
            results[name] = run_classifier(name, train, validation, test, classes)
            scores = results[name]["test"]
            print(name, json.dumps(results[name]["training"]), flush=True)
            print(
                name,
                json.dumps(scores["detection"]),
                "macro_f1",
                scores["classification"]["macro_f1"],
                flush=True,
            )
        text = json.dumps(report, indent=2, allow_nan=False)
        REPORT.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
