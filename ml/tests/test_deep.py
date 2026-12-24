import numpy as np
import pandas as pd
import pytest
import torch
from torch.nn import functional

from ml.data.schema import NORMAL
from ml.features.neural import signed_log
from ml.features.sequences import host_windows
from ml.tests.test_training import synthetic_flows
from ml.training import train_deep
from ml.training.dataset import load_normal_windows
from ml.training.networks import FlowANN, FlowCNN, LSTMAutoencoder
from ml.training.torch_loop import fit


def test_signed_log_keeps_sign_and_order():
    result = signed_log(np.array([-100.0, 0.0, 100.0]))
    assert result[1] == 0
    assert result[0] == -result[2]


def test_windows_group_by_host_in_time_order():
    flows = pd.DataFrame(
        {
            "source": ["b", "a", "a", "b", "a", "a", "a"],
            "stime": [1, 4, 2, 0, 1, 500, 3],
        }
    )
    # Host a, by time: rows 4, 2, 6, 1, 5. The odd row left over is dropped.
    assert host_windows(flows, 2, 60).tolist() == [[4, 2], [6, 1], [3, 0]]


def test_windows_spanning_too_long_are_dropped():
    flows = pd.DataFrame({"source": ["a"] * 4, "stime": [0, 1, 2, 900]})
    assert host_windows(flows, 2, 60).tolist() == [[0, 1]]


def test_normal_windows_load_in_sequence_and_skip_attacks(tmp_path):
    flows = synthetic_flows(400)
    flows["source"] = np.where(np.arange(400) % 2, "a", "b")
    flows["stime"] = np.arange(400)[::-1]
    flows["label"] = (flows["stime"] < 100).astype("int8")
    path = tmp_path / "train.parquet"
    flows.to_parquet(path)

    loaded = load_normal_windows(path, 5, 60, count=8, seed=0)
    assert len(loaded) == 40
    assert loaded["label"].sum() == 0
    for _, window in loaded.groupby(np.arange(40) // 5):
        assert window["source"].nunique() == 1
        assert (window["stime"].diff().dropna() == 2).all()


def test_output_shapes():
    assert FlowANN(50, 10)(torch.zeros(4, 50)).shape == (4, 10)
    assert FlowCNN(50, 10)(torch.zeros(4, 50)).shape == (4, 10)
    assert LSTMAutoencoder(50)(torch.zeros(4, 10, 50)).shape == (4, 10, 50)


def test_fit_restores_the_best_epoch():
    model = torch.nn.Linear(1, 1)
    x = torch.ones(8, 1)
    # Training pulls the output to 1 while validation wants the starting value,
    # so the first epoch is the best one.
    start = model(x).detach()
    history = fit(
        model,
        lambda m, i: functional.mse_loss(m(x[i]), start[i] + 1),
        8,
        lambda m, i: functional.mse_loss(m(x[i]), start[i]),
        8,
        epochs=10,
        patience=2,
        learning_rate=0.05,
    )
    assert history["best_epoch"] == 1
    assert len(history["validation_loss"]) == 3


@pytest.fixture
def models_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXGUARD_DATA_DIR", str(tmp_path))
    return tmp_path / "models"


@pytest.mark.parametrize("name", ["ann", "cnn"])
def test_networks_learn_a_simple_pattern(name, models_folder):
    # Enough rows for a few hundred weight updates before early stopping.
    train = synthetic_flows(20_000)
    held_out = synthetic_flows(seed=1)
    result = train_deep.run_classifier(
        name, train, held_out, held_out, ["DoS", NORMAL], epochs=10
    )
    assert result["test"]["detection"]["recall"] > 0.9
    assert (models_folder / f"{name}.pt").exists()


def test_autoencoder_flags_unusual_sequences(models_folder):
    def sequences(seed, attacks):
        flows = synthetic_flows(3000, seed)
        flows["source"] = "host"
        flows["stime"] = np.arange(len(flows)) // 10
        flows["label"] = 0
        if attacks:
            flows.loc[2500:, "label"] = 1
            flows.loc[2500:, "sbytes"] += 1000
        return flows

    settings = train_deep.AUTOENCODER | {"epochs": 3}
    held_out = sequences(1, attacks=True)
    result = train_deep.run_autoencoder(
        sequences(0, attacks=False), held_out, held_out, True, settings
    )
    assert result["test"]["detection"]["roc_auc"] > 0.95
