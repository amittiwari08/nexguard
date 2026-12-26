"""Request and response contracts for predictions."""

from typing import Annotated

from ml.features.preprocess import (
    BLANK_MEANS_ZERO,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    TTL_FEATURES,
)
from pydantic import BaseModel, ConfigDict, Field, create_model

MAX_BATCH = 1000

# A Fuzzers attack from the test period of UNSW-NB15, shown in the API docs.
EXAMPLE_FLOW = {
    "dur": 0.977718,
    "sbytes": 1066.0,
    "dbytes": 756.0,
    "sttl": 254.0,
    "dttl": 252.0,
    "sloss": 3.0,
    "dloss": 2.0,
    "sload": 8002.31,
    "dload": 5416.69,
    "spkts": 12.0,
    "dpkts": 8.0,
    "swin": 255.0,
    "dwin": 255.0,
    "smeansz": 89.0,
    "dmeansz": 95.0,
    "trans_depth": 0.0,
    "res_bdy_len": 0.0,
    "sjit": 5588.86,
    "djit": 221.62,
    "sintpkt": 88.8835,
    "dintpkt": 127.747,
    "tcprtt": 0.159848,
    "synack": 0.082812,
    "ackdat": 0.077036,
    "is_sm_ips_ports": 0.0,
    "ct_state_ttl": 1.0,
    "ct_flw_http_mthd": 0.0,
    "is_ftp_login": 0.0,
    "ct_ftp_cmd": 0.0,
    "ct_srv_src": 3.0,
    "ct_srv_dst": 2.0,
    "ct_dst_ltm": 2.0,
    "ct_src_ltm": 2.0,
    "ct_src_dport_ltm": 2.0,
    "ct_dst_sport_ltm": 1.0,
    "ct_dst_src_ltm": 2.0,
    "proto": "tcp",
    "state": "fin",
    "service": "-",
}

Amount = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]
Text = Annotated[str, Field(min_length=1, max_length=32)]


def _numeric_field(name: str) -> tuple:
    if name in TTL_FEATURES:
        # Needed only when the configured detector was trained with them.
        return (Amount | None, None)
    return (Amount, 0 if name in BLANK_MEANS_ZERO else ...)


# Built from the training feature list, so the two cannot drift apart.
FlowFeatures = create_model(
    "FlowFeatures",
    __config__=ConfigDict(extra="forbid", json_schema_extra={"example": EXAMPLE_FLOW}),
    __doc__="One network flow, described by the UNSW-NB15 features.",
    **{name: _numeric_field(name) for name in NUMERIC_FEATURES},
    **{name: (Text, ...) for name in CATEGORICAL_FEATURES},
)


class BatchRequest(BaseModel):
    flows: Annotated[list[FlowFeatures], Field(min_length=1, max_length=MAX_BATCH)]


class Prediction(BaseModel):
    is_attack: bool
    # The most likely attack type; None when no alert is raised.
    attack_type: str | None
    attack_probability: float
    class_probabilities: dict[str, float]


class PredictionResponse(Prediction):
    detector: str
    threshold: float
    # Whether the verdict was saved in the detection history.
    stored: bool


class BatchResponse(BaseModel):
    detector: str
    threshold: float
    flows: int
    attacks: int
    attacks_by_type: dict[str, int]
    stored: bool
    predictions: list[Prediction]


class Contribution(BaseModel):
    feature: str
    value: str | float
    # Positive pushes towards the explained class, negative pushes away from it.
    shap: float


class ExplanationResponse(BaseModel):
    prediction: PredictionResponse
    explained_class: str
    base_score: float
    raw_score: float
    contributions: list[Contribution]
    other_features_shap: float
    note: str
