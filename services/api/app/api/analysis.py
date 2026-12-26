"""Anomaly detection and attack volume forecasting endpoints."""

from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request
from ml.data.schema import NORMAL
from ml.forecasting.series import HORIZON

from app.api.predictions import prepare
from app.schemas.analysis import (
    AnomalyResponse,
    ForecastRequest,
    ForecastResponse,
)
from app.schemas.predictions import BatchRequest
from app.services.anomaly import AnomalyDetector
from app.services.forecaster import Forecaster
from app.services.model_store import ModelStore

router = APIRouter(prefix="/api/v1", tags=["analysis"])

ANOMALY_NOTE = (
    "Unusual does not mean malicious. On test data this kind of model misses most "
    "attacks, because they look like ordinary traffic; use it next to the detector."
)
FORECAST_NOTE = (
    "An estimate of volume, not a prediction of individual attacks. The model was "
    "trained on lab traffic whose attack schedule repeats about every two hours."
)


def get_anomaly_detector(request: Request) -> AnomalyDetector:
    if request.app.state.anomaly_detector is None:
        raise HTTPException(503, "No anomaly detector is loaded. Train the models.")
    return request.app.state.anomaly_detector


def get_forecaster(request: Request) -> Forecaster:
    if request.app.state.forecaster is None:
        raise HTTPException(503, "No forecasting model is loaded. Train the models.")
    return request.app.state.forecaster


@router.post("/anomalies")
def find_anomalies(
    request: BatchRequest,
    detector: Annotated[AnomalyDetector, Depends(get_anomaly_detector)],
) -> AnomalyResponse:
    """Find flows that look unlike normal traffic, without using attack labels."""
    results = detector.score(prepare(detector, request.flows))
    return AnomalyResponse(
        detector=detector.name,
        threshold=detector.threshold,
        flows=len(results),
        anomalies=sum(result.is_anomaly for result in results),
        results=results,
        note=ANOMALY_NOTE,
    )


@router.post("/forecast")
def forecast(
    body: ForecastRequest,
    request: Request,
    forecaster: Annotated[Forecaster, Depends(get_forecaster)],
) -> ForecastResponse:
    """Estimate how many attacks the next five minutes will bring."""
    unknown = set().union(*body.minutes) - set(forecaster.categories)
    if unknown:
        raise HTTPException(
            422,
            f"Unknown categories: {', '.join(sorted(unknown))}. "
            f"Choose from: {', '.join(forecaster.categories)}.",
        )
    counts = pd.DataFrame(body.minutes, columns=forecaster.categories).fillna(0)
    expected = forecaster.model.forecast(counts)
    store: ModelStore = request.app.state.model_store
    report = store.reports.get("forecasting")
    return ForecastResponse(
        horizon_minutes=HORIZON,
        expected_attacks=round(expected, 1),
        attacks_in_last_period=int(
            counts.tail(HORIZON).drop(columns=NORMAL).to_numpy().sum()
        ),
        high_risk_threshold=forecaster.high_risk,
        risk="high" if expected >= forecaster.high_risk else "normal",
        typical_error=report["results"]["lstm"]["test"]["mae"] if report else None,
        note=FORECAST_NOTE,
    )
