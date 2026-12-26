"""The detector here is a tiny model trained on synthetic flows."""

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.features.preprocess import (
    CATEGORICAL_FEATURES,
    FEATURES,
    NUMERIC_FEATURES,
    TTL_FEATURES,
)
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier

from app.core.config import Settings
from app.main import create_app
from app.schemas.predictions import EXAMPLE_FLOW, MAX_BATCH, FlowFeatures

PREDICT = "/api/v1/predict"
CLASSES = ["DoS", "Fuzzers", "Normal"]


def make_flow(**changes):
    """A synthetic flow: long ones are DoS, and heavy ones are Fuzzers."""
    flow = dict.fromkeys(NUMERIC_FEATURES, 1.0)
    flow |= {"proto": "tcp", "state": "FIN", "service": "-"}
    return flow | changes


def save_detector(folder, name):
    numeric = [
        c for c in NUMERIC_FEATURES if c not in TTL_FEATURES or name == "xgboost"
    ]
    kinds = [make_flow(dur=50), make_flow(sbytes=9000), make_flow()]
    flows = pd.DataFrame(kinds * 60).replace({"FIN": "fin", "-": "unknown"})
    encode = ColumnTransformer(
        [
            ("numeric", "passthrough", numeric),
            (
                "text",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ]
    )
    pipeline = Pipeline(
        [("encode", encode), ("model", XGBClassifier(n_estimators=20, n_jobs=1))]
    )
    features = numeric + CATEGORICAL_FEATURES
    pipeline.fit(flows[features], np.tile([0, 1, 2], 60))
    folder.mkdir()
    joblib.dump(
        {
            "pipeline": pipeline,
            "classes": CLASSES,
            "threshold": 0.5,
            "features": features,
        },
        folder / f"{name}.joblib",
    )


@pytest.fixture(scope="module", params=["xgboost_no_ttl", "xgboost"])
def served(request, tmp_path_factory):
    folder = tmp_path_factory.mktemp("data")
    save_detector(folder / "models", request.param)
    settings = Settings(data_dir=folder, detector_model=request.param)
    with TestClient(create_app(settings)) as client:
        yield client


def test_predicts_attack_type(served):
    body = served.post(PREDICT, json=make_flow(dur=50)).json()
    assert (body["is_attack"], body["attack_type"]) == (True, "DoS")
    assert body["attack_probability"] >= body["threshold"]
    assert sum(body["class_probabilities"].values()) == pytest.approx(1, abs=1e-5)


def test_normal_flow_has_no_attack_type(served):
    body = served.post(PREDICT, json=make_flow()).json()
    assert (body["is_attack"], body["attack_type"]) == (False, None)


def test_batch_keeps_order_and_agrees_with_single(served):
    flows = [make_flow(sbytes=9000), make_flow(), make_flow(dur=50)]
    body = served.post(f"{PREDICT}/batch", json={"flows": flows}).json()
    assert [p["attack_type"] for p in body["predictions"]] == ["Fuzzers", None, "DoS"]
    assert (body["flows"], body["attacks"]) == (3, 2)
    assert body["attacks_by_type"] == {"Fuzzers": 1, "DoS": 1}
    single = served.post(PREDICT, json=flows[0]).json()
    assert body["predictions"][0]["attack_probability"] == pytest.approx(
        single["attack_probability"]
    )


@pytest.mark.parametrize("flow", [make_flow(dur=50), make_flow()])
def test_explanation_matches_the_verdict_and_adds_up(served, flow):
    body = served.post("/api/v1/explain?top=3", json=flow).json()
    assert body["explained_class"] == (body["prediction"]["attack_type"] or "Normal")
    assert len(body["contributions"]) == 3
    total = sum(c["shap"] for c in body["contributions"]) + body["other_features_shap"]
    assert body["base_score"] + total == pytest.approx(body["raw_score"])
    assert "dur" in [c["feature"] for c in body["contributions"]]


def test_unseen_text_is_accepted(served):
    response = served.post(PREDICT, json=make_flow(proto="brand-new"))
    assert response.status_code == 200


def test_ttl_is_needed_only_by_models_that_use_it(served):
    flow = {k: v for k, v in make_flow().items() if k not in TTL_FEATURES}
    response = served.post(PREDICT, json=flow)
    if "sttl" in served.app.state.detector.features:
        assert response.status_code == 422
        assert "sttl" in response.json()["detail"]
    else:
        assert response.status_code == 200


@pytest.mark.parametrize(
    "changes", [{"dur": -1}, {"dur": "abc"}, {"dur": None}, {"surprise": 1}]
)
def test_invalid_flow_is_rejected(served, changes):
    assert served.post(PREDICT, json=make_flow(**changes)).status_code == 422


def test_batch_size_is_limited(served):
    for flows in ([], [make_flow()] * (MAX_BATCH + 1)):
        response = served.post(f"{PREDICT}/batch", json={"flows": flows})
        assert response.status_code == 422


@pytest.mark.parametrize("path", [PREDICT, "/api/v1/explain"])
def test_without_a_model_the_answer_is_503(client, path):
    assert client.post(path, json=make_flow()).status_code == 503


def test_request_fields_match_the_training_features():
    assert set(FlowFeatures.model_fields) == set(FEATURES)
    FlowFeatures(**EXAMPLE_FLOW)
