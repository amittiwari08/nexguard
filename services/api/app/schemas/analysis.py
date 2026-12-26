"""Request and response contracts for anomaly detection and forecasting."""

from typing import Annotated, Literal

from ml.forecasting.series import HISTORY
from pydantic import BaseModel, Field

Count = Annotated[int, Field(ge=0, le=10_000_000)]


class AnomalyResult(BaseModel):
    is_anomaly: bool
    # Higher means more unusual. This is not a probability.
    score: float


class AnomalyResponse(BaseModel):
    detector: str
    threshold: float
    flows: int
    anomalies: int
    results: list[AnomalyResult]
    note: str


class ForecastRequest(BaseModel):
    minutes: Annotated[
        list[dict[str, Count]],
        Field(
            min_length=HISTORY,
            max_length=1440,
            description=(
                "Flows per category in each minute, oldest first and without gaps. "
                "Leave out categories that did not occur; use {} for a quiet minute."
            ),
            json_schema_extra={
                "example": [{"Normal": 1200, "Exploits": 40, "Fuzzers": 25}] * HISTORY
            },
        ),
    ]


class ForecastResponse(BaseModel):
    horizon_minutes: int
    expected_attacks: float
    # The simplest possible forecast, for comparison.
    attacks_in_last_period: int
    high_risk_threshold: float
    risk: Literal["high", "normal"]
    # Average error on the test set; None if the report is missing.
    typical_error: float | None
    note: str
