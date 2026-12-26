"""Anomaly detection, forecasting and history, with models built on synthetic data."""

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.features.preprocess import CATEGORICAL_FEATURES, FEATURES, NUMERIC_FEATURES
from ml.forecasting.series import HISTORY
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sqlalchemy import text

from app.core.config import Settings
from app.main import create_app
from app.services.history import loggable
from tests.test_predictions import make_flow, save_detector

ANOMALIES = "/api/v1/anomalies"
FORECAST = "/api/v1/forecast"
DETECTIONS = "/api/v1/detections"
BATCH = "/api/v1/predict/batch"


def save_isolation_forest(folder):
    random = np.random.default_rng(0)
    flows = pd.DataFrame(
        random.normal(1, 0.1, (300, len(NUMERIC_FEATURES))), columns=NUMERIC_FEATURES
    )
    flows[CATEGORICAL_FEATURES] = "tcp"
    encode = ColumnTransformer([("numeric", "passthrough", NUMERIC_FEATURES)])
    model = IsolationForest(n_estimators=50, random_state=0)
    pipeline = Pipeline([("encode", encode), ("model", model)]).fit(flows)
    threshold = float(np.quantile(-pipeline.score_samples(flows), 0.99))
    joblib.dump(
        {
            "pipeline": pipeline,
            "classes": [],
            "threshold": threshold,
            "features": FEATURES,
        },
        folder / "isolation_forest.joblib",
    )


def save_forecaster(folder):
    """All weights are zero, so the forecast is always exp(centre) - 1 = 99."""
    sizes = {
        "lstm.weight_ih_l0": (8, 2),
        "lstm.weight_hh_l0": (8, 2),
        "lstm.bias_ih_l0": 8,
        "lstm.bias_hh_l0": 8,
        "output.weight": (1, 2),
        "output.bias": 1,
    }
    lstm = {
        "state": {name: np.zeros(size, "float32") for name, size in sizes.items()},
        "columns": ["DoS", "Normal"],
        "mean": np.zeros(2),
        "std": np.ones(2),
        "centre": float(np.log(100)),
    }
    joblib.dump(
        {"lstm": lstm, "metadata": {"high_risk": 80.0}}, folder / "forecasting.joblib"
    )


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    folder = tmp_path_factory.mktemp("data")
    save_detector(folder / "models", "xgboost_no_ttl")
    save_isolation_forest(folder / "models")
    save_forecaster(folder / "models")
    return folder


@pytest.fixture
def served(data_dir, tmp_path):
    """Trained models with a new, empty history for each test."""
    url = f"sqlite:///{(tmp_path / 'history.db').as_posix()}"
    settings = Settings(data_dir=data_dir, database_url=url)
    with TestClient(create_app(settings)) as client:
        yield client


def test_unusual_flow_is_an_anomaly(served):
    unusual = make_flow() | dict.fromkeys(NUMERIC_FEATURES[:20], 500.0)
    body = served.post(ANOMALIES, json={"flows": [make_flow(), unusual]}).json()
    assert [result["is_anomaly"] for result in body["results"]] == [False, True]
    assert body["anomalies"] == 1
    assert "not mean malicious" in body["note"]


def test_forecast_reports_risk_and_a_baseline(served):
    minutes = [{"Normal": 100, "DoS": 3}] * (HISTORY - 1) + [{}]
    body = served.post(FORECAST, json={"minutes": minutes}).json()
    assert body["expected_attacks"] == pytest.approx(99, abs=0.1)
    assert (body["risk"], body["high_risk_threshold"]) == ("high", 80)
    # Four of the last five minutes had three attacks, and one was quiet.
    assert body["attacks_in_last_period"] == 12
    assert body["typical_error"] > 0


@pytest.mark.parametrize(
    "minutes",
    [
        [{"Normal": 1}] * (HISTORY - 1),
        [{"Normal": -1}] * HISTORY,
        [{"Martians": 1}] * HISTORY,
    ],
)
def test_invalid_forecast_request_is_rejected(served, minutes):
    assert served.post(FORECAST, json={"minutes": minutes}).status_code == 422


def test_verdicts_are_stored_newest_first(served):
    assert served.post("/api/v1/predict", json=make_flow()).json()["stored"] is True
    flows = [make_flow(sbytes=9000), make_flow(dur=50)]
    served.post(f"{BATCH}?origin=replay", json={"flows": flows})
    items = served.get(DETECTIONS).json()["items"]
    assert [item["attack_type"] for item in items] == ["DoS", "Fuzzers", None]
    assert [item["origin"] for item in items] == ["replay", "replay", "manual"]
    assert items[0]["dur"] == 50
    assert items[0]["created_at"].endswith("Z")


def test_history_filters_and_pages(served):
    flows = [make_flow(dur=50), make_flow(), make_flow(sbytes=9000)] * 3
    served.post(BATCH, json={"flows": flows})

    def types(query):
        items = served.get(f"{DETECTIONS}?{query}").json()["items"]
        return [item["attack_type"] for item in items]

    assert types("attacks_only=true") == ["Fuzzers", "DoS"] * 3
    assert types("attack_type=DoS") == ["DoS"] * 3
    assert types("origin=replay") == []

    seen, before = [], None
    while True:
        query = "limit=4" + (f"&before_id={before}" if before else "")
        page = served.get(f"{DETECTIONS}?{query}").json()
        seen += [item["id"] for item in page["items"]]
        before = page["next_before_id"]
        if before is None:
            break
    assert seen == sorted(seen, reverse=True)
    assert len(seen) == len(set(seen)) == 9


def test_summary_counts_by_type_and_origin(served):
    empty = served.get(f"{DETECTIONS}/summary").json()
    assert (empty["flows"], empty["attacks"], empty["first_at"]) == (0, 0, None)
    flows = [make_flow(dur=50), make_flow(dur=60), make_flow(sbytes=9000), make_flow()]
    served.post(BATCH, json={"flows": flows})
    body = served.get(f"{DETECTIONS}/summary").json()
    assert (body["flows"], body["attacks"]) == (4, 3)
    assert body["attacks_by_type"] == {"DoS": 2, "Fuzzers": 1}
    assert served.get(f"{DETECTIONS}/summary?origin=replay").json()["flows"] == 0


def test_explaining_does_not_add_history(served):
    body = served.post("/api/v1/explain", json=make_flow(dur=50)).json()
    assert body["prediction"]["stored"] is False
    assert served.get(DETECTIONS).json()["items"] == []


def test_verdict_survives_a_database_problem(served):
    with served.app.state.history.engine.begin() as connection:
        connection.execute(text("DROP TABLE detections"))
    body = served.post("/api/v1/predict", json=make_flow(dur=50)).json()
    assert (body["attack_type"], body["stored"]) == ("DoS", False)


def test_history_survives_a_restart(data_dir, tmp_path):
    url = f"sqlite:///{(tmp_path / 'kept.db').as_posix()}"
    settings = Settings(data_dir=data_dir, database_url=url)
    with TestClient(create_app(settings)) as client:
        client.post("/api/v1/predict", json=make_flow())
    with TestClient(create_app(settings)) as client:
        assert client.get(f"{DETECTIONS}/summary").json()["flows"] == 1


def test_without_models_the_answer_is_503(client):
    flows = {"flows": [make_flow()]}
    assert client.post(ANOMALIES, json=flows).status_code == 503
    minutes = {"minutes": [{}] * HISTORY}
    assert client.post(FORECAST, json=minutes).status_code == 503


def test_database_password_is_not_logged():
    shown = loggable("postgresql://nexguard:example-only@db/nexguard")
    assert "example-only" not in shown
    assert "nexguard" in shown
