"""Replay of recorded traffic. The recording here is synthetic."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.forecasting.series import HISTORY

from app.core.config import Settings
from app.main import create_app
from tests.test_analysis import save_forecaster
from tests.test_predictions import make_flow, save_detector

REPLAY = "/api/v1/replay"
TEST_START = pd.Timestamp("2015-02-18T10:00Z")


@pytest.fixture
def recorded(tmp_path, database_url):
    save_detector(tmp_path / "models", "xgboost_no_ttl")
    save_forecaster(tmp_path / "models")
    folder = tmp_path / "processed" / "unsw-nb15"
    folder.mkdir(parents=True)
    rows = [
        make_flow(sbytes=9000, stime=30, category="Fuzzers"),
        make_flow(stime=10, category="Normal"),
        make_flow(dur=50, stime=20, category="DoS"),
    ]
    pd.DataFrame(rows).to_parquet(folder / "test.parquet")
    begin = TEST_START - pd.Timedelta(minutes=HISTORY)
    minutes = begin.value // 10**9 + 60 * pd.RangeIndex(HISTORY + 10)
    pd.DataFrame({"DoS": 2, "Normal": 9}, index=minutes).to_parquet(
        folder / "minutes.parquet"
    )
    settings = Settings(data_dir=tmp_path, database_url=database_url)
    with TestClient(create_app(settings)) as client:
        yield client


def test_flows_come_in_time_order_with_true_labels(recorded):
    assert recorded.get(REPLAY).json()["flows"] == 3
    body = recorded.get(f"{REPLAY}/flows?count=2").json()
    assert [flow["actual_type"] for flow in body["flows"]] == [None, "DoS"]
    assert body["next_start"] == 2
    assert body["flows"][0]["recorded_at"] == "1970-01-01T00:00:10Z"


def test_steps_are_judged_and_stored_as_replay(recorded):
    first = recorded.post(f"{REPLAY}/step?count=2").json()
    last = recorded.post(f"{REPLAY}/step?start={first['next_start']}&count=2").json()
    judged = first["judged"] + last["judged"]
    assert [item["prediction"]["attack_type"] for item in judged] == [
        None,
        "DoS",
        "Fuzzers",
    ]
    assert (last["next_start"], last["stored"]) == (None, True)
    assert recorded.post(f"{REPLAY}/step?start=99").json()["judged"] == []
    summary = recorded.get("/api/v1/detections/summary?origin=replay").json()
    assert (summary["flows"], summary["attacks"]) == (3, 2)


def test_forecasts_are_compared_with_what_happened(recorded):
    points = recorded.get(f"{REPLAY}/forecast").json()["points"]
    # Ten minutes were recorded; the last five have no complete outcome.
    assert len(points) == 5
    assert points[0]["made_at"] == "2015-02-18T10:00:00Z"
    assert {(p["actual"], p["last_period"]) for p in points} == {(10, 10)}
    assert points[0]["forecast"] == pytest.approx(99, abs=0.1)


def test_missing_recording(client):
    assert client.get(REPLAY).json()["available"] is False
    assert client.get(f"{REPLAY}/flows").status_code == 503


def test_global_explanation_and_dataset_reports(client):
    drivers = client.get("/api/v1/explain/summary").json()
    assert set(drivers["mean_absolute_shap_by_class"]) >= {"Normal", "Fuzzers"}
    dataset = client.get("/api/v1/dataset").json()
    assert dataset["splits"]["test"]["categories"]["Normal"] > 0
