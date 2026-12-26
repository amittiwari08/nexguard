import numpy as np
import pytest

from ml.data.schema import NORMAL
from ml.explain.explainer import FlowExplainer, original_feature
from ml.tests.test_training import synthetic_flows
from ml.training.train_classical import build_classifier, feature_columns, tree_pipeline


@pytest.fixture(scope="module")
def explainer():
    flows = synthetic_flows(1500)
    flows["shape"] = np.arange(len(flows)) % 3
    # Three classes, because XGBoost scores two classes with a single output.
    codes = np.where(flows["label"] == 0, 1, np.where(flows["shape"] == 0, 0, 2))
    flows.loc[codes == 2, "sbytes"] += 10
    columns = feature_columns(use_ttl=True)
    pipeline = tree_pipeline(build_classifier("xgboost"), use_ttl=True)
    pipeline.fit(flows[columns], codes)
    return FlowExplainer(
        {
            "pipeline": pipeline,
            "classes": ["DoS", NORMAL, "Fuzzers"],
            "features": columns,
        }
    )


def test_encoded_names_map_to_original_features():
    assert original_feature("numeric__ct_state_ttl") == "ct_state_ttl"
    assert original_feature("text__proto_infrequent_sklearn") == "proto"


def test_contributions_add_up_to_the_model_output(explainer):
    result = explainer.contributions(synthetic_flows(50, seed=2))
    scores = result.base + result.values.sum(axis=2)
    exp = np.exp(scores - scores.max(axis=1, keepdims=True))
    softmax = exp / exp.sum(axis=1, keepdims=True)
    np.testing.assert_allclose(softmax, result.probabilities, atol=1e-4)


def test_explanation_names_the_feature_that_matters(explainer):
    flows = synthetic_flows(50, seed=3)
    explanation = explainer.explain(flows[flows["label"] == 1].head(1), top=3)[0]
    assert explanation["predicted_class"] != NORMAL
    assert len(explanation["contributions"]) == 3
    assert "dur" in [c["feature"] for c in explanation["contributions"]]


def test_a_chosen_class_can_be_explained(explainer):
    flows = synthetic_flows(5, seed=4)
    explanation = explainer.explain(flows.head(1), targets=["DoS"])[0]
    probabilities = explainer.contributions(flows.head(1)).probabilities
    assert explanation["predicted_class"] == "DoS"
    assert explanation["probability"] == pytest.approx(float(probabilities[0, 0]))
