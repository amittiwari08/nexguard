import json

import joblib
import pytest
from fastapi.testclient import TestClient

from app.core.config import REPOSITORY_ROOT, Settings
from app.main import create_app
from app.services.model_store import CATALOG, REPORTS

MODELS = "/api/v1/models"
REPORTS_DIR = Settings.model_fields["reports_dir"].default


def client_for(tmp_path, **settings):
    return TestClient(create_app(Settings(data_dir=tmp_path, **settings)))


def save_model(tmp_path, name, threshold):
    """Save a stand-in with the same structure as a trained model."""
    (tmp_path / "models").mkdir(exist_ok=True)
    saved = {
        "pipeline": None,
        "classes": ["DoS", "Normal"],
        "threshold": threshold,
        "features": ["dur"],
    }
    joblib.dump(saved, tmp_path / "models" / f"{name}.joblib")


def reported(name):
    report = json.loads((REPORTS_DIR / f"{CATALOG[name].report}.json").read_text())
    return report["results"][name]


def test_api_works_without_trained_models(client):
    models = client.get(MODELS).json()
    assert [model["name"] for model in models] == list(CATALOG)
    assert not any(model["loaded"] or model["file_available"] for model in models)
    assert client.get("/api/v1/health").status_code == 200


def test_served_model_is_loaded(tmp_path):
    threshold = reported("random_forest_no_ttl")["test"]["detection"]["threshold"]
    save_model(tmp_path, "random_forest_no_ttl", threshold)
    save_model(tmp_path, "random_forest", 0.5)
    with client_for(tmp_path, detector_model="random_forest_no_ttl") as client:
        models = {model["name"]: model for model in client.get(MODELS).json()}
        detail = client.get(f"{MODELS}/random_forest_no_ttl").json()
    served = models["random_forest_no_ttl"]
    assert (served["loaded"], served["role"]) == (True, "detector")
    assert served["matches_report"] is True
    # Available on disk, but not configured to be served, so not in memory.
    other = models["random_forest"]
    assert (other["file_available"], other["loaded"]) == (True, False)
    assert detail["features"] == ["dur"]


def test_model_from_another_training_run_is_flagged(tmp_path):
    save_model(tmp_path, "random_forest_no_ttl", 0.123)
    with client_for(tmp_path, detector_model="random_forest_no_ttl") as client:
        assert (
            client.get(f"{MODELS}/random_forest_no_ttl").json()["matches_report"]
            is False
        )


def test_comparison_repeats_the_recorded_test_scores(client):
    body = client.get(f"{MODELS}/comparison").json()
    rows = {row["name"]: row for row in body["detectors"]}
    assert list(rows) == list(CATALOG)
    for name, row in rows.items():
        assert row["recall"] == reported(name)["test"]["detection"]["recall"]
    assert rows["lstm_autoencoder"]["scored_on"] == "windows"
    assert rows["majority_baseline"]["host_check"] is None
    assert rows["xgboost"]["host_check"]["attacker_machines"] > 0.1
    assert {row["name"] for row in body["forecasting"]["models"]} >= {
        "persistence",
        "lstm",
    }


@pytest.mark.parametrize("name", CATALOG)
def test_every_model_has_details(client, name):
    response = client.get(f"{MODELS}/{name}")
    assert response.status_code == 200
    body = response.json()
    assert body["test"]["detection"]["recall"] == pytest.approx(
        reported(name)["test"]["detection"]["recall"]
    )
    assert body["train_seconds"] > 0


def test_unknown_model(client):
    response = client.get(f"{MODELS}/no-such-model")
    assert response.status_code == 404
    assert "xgboost" in response.json()["detail"]


def test_missing_reports_give_503(tmp_path):
    with client_for(tmp_path, reports_dir=tmp_path) as client:
        assert client.get(MODELS).status_code == 200
        response = client.get(f"{MODELS}/comparison")
    assert response.status_code == 503
    assert "missing" in response.json()["detail"]


def test_reports_are_committed():
    assert all((REPORTS_DIR / f"{name}.json").is_file() for name in REPORTS)


def test_saved_models_use_the_same_library_versions():
    def pins(path):
        lines = path.read_text(encoding="utf-8").splitlines()
        return dict(line.split("==") for line in lines if "==" in line)

    api = pins(REPOSITORY_ROOT / "services" / "api" / "requirements.txt")
    training = pins(REPOSITORY_ROOT / "ml" / "requirements.txt")
    for package in ("joblib", "scikit-learn", "xgboost-cpu", "numpy", "pandas"):
        assert api[package] == training[package]
