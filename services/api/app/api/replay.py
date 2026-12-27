"""Replay recorded test traffic through the real models."""

from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from ml.forecasting.series import HORIZON

from app.api.analysis import get_forecaster
from app.api.history import HistoryDep
from app.api.predictions import DetectorDep, prepare
from app.schemas.replay import (
    ForecastReplay,
    JudgedFlow,
    RecordedFlows,
    ReplayInfo,
    ReplayStep,
)
from app.services.forecaster import Forecaster
from app.services.replay import ReplaySource

router = APIRouter(prefix="/api/v1/replay", tags=["replay"])

SOURCE = "UNSW-NB15 test period, 18 February 2015 (simulated lab traffic)"

Start = Annotated[int, Query(ge=0)]
Count = Annotated[int, Query(ge=1, le=200)]


def get_source(request: Request) -> ReplaySource:
    source = request.app.state.replay
    if not source.available:
        raise HTTPException(503, "No recorded traffic. Run python -m ml.data.prepare.")
    return source


SourceDep = Annotated[ReplaySource, Depends(get_source)]


def next_start(source: ReplaySource, start: int, count: int) -> int | None:
    return start + count if start + count < source.total else None


@router.get("")
def replay_info(request: Request) -> ReplayInfo:
    source: ReplaySource = request.app.state.replay
    return ReplayInfo(
        available=source.available,
        source=SOURCE,
        flows=source.total if source.available else 0,
    )


@router.get("/flows")
def recorded_flows(
    source: SourceDep, start: Start = 0, count: Count = 50
) -> RecordedFlows:
    """Return recorded flows with their true labels, without judging them."""
    return RecordedFlows(
        flows=source.flows(start, count), next_start=next_start(source, start, count)
    )


@router.post("/step")
def replay_step(
    source: SourceDep,
    detector: DetectorDep,
    history: HistoryDep,
    start: Start = 0,
    count: Count = 50,
) -> ReplayStep:
    """Judge the next recorded flows and store the verdicts as "replay"."""
    recorded = source.flows(start, count)
    if not recorded:
        return ReplayStep(judged=[], next_start=None, stored=False)
    flows = [item.features for item in recorded]
    predictions = detector.predict(prepare(detector, flows))
    stored = history.record(
        flows, predictions, detector.name, detector.threshold, "replay"
    )
    return ReplayStep(
        judged=[
            JudgedFlow(flow=flow, prediction=prediction)
            for flow, prediction in zip(recorded, predictions, strict=True)
        ],
        next_start=next_start(source, start, count),
        stored=stored,
    )


@router.get("/forecast")
def replay_forecast(
    request: Request,
    source: SourceDep,
    forecaster: Annotated[Forecaster, Depends(get_forecaster)],
) -> ForecastReplay:
    """Compare the model's forecasts with what happened in the test period."""
    dataset = request.app.state.model_store.report("dataset")
    return ForecastReplay(
        horizon_minutes=HORIZON,
        high_risk_threshold=forecaster.high_risk,
        points=source.forecasts(forecaster, pd.Timestamp(dataset["test_start"])),
    )
