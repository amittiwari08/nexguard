"""Contracts for replaying recorded dataset traffic."""

from datetime import datetime

from pydantic import BaseModel

from app.schemas.predictions import FlowFeatures, Prediction


class ReplayInfo(BaseModel):
    available: bool
    source: str
    flows: int


class RecordedFlow(BaseModel):
    position: int
    recorded_at: datetime
    # The dataset's own label; None means normal traffic.
    actual_type: str | None
    features: FlowFeatures


class RecordedFlows(BaseModel):
    flows: list[RecordedFlow]
    # None when the recording is finished.
    next_start: int | None


class JudgedFlow(BaseModel):
    flow: RecordedFlow
    prediction: Prediction


class ReplayStep(BaseModel):
    judged: list[JudgedFlow]
    next_start: int | None
    stored: bool


class ForecastPoint(BaseModel):
    made_at: datetime
    # All three count attacks in five minutes.
    forecast: float
    actual: int
    last_period: int


class ForecastReplay(BaseModel):
    horizon_minutes: int
    high_risk_threshold: float
    points: list[ForecastPoint]
