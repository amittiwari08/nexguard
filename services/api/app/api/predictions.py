"""Attack prediction and explanation endpoints."""

from collections import Counter
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.history import HistoryDep
from app.schemas.history import Origin
from app.schemas.predictions import (
    BatchRequest,
    BatchResponse,
    ExplanationResponse,
    FlowFeatures,
    PredictionResponse,
)
from app.services.detector import (
    Detector,
    ExplanationUnavailableError,
    FlowModel,
    MissingFeaturesError,
)

router = APIRouter(prefix="/api/v1", tags=["predictions"])

NOTE = (
    "Shows what the model used, not what caused the traffic. Some features also "
    "reflect the lab network where the training data was recorded."
)


def get_detector(request: Request) -> Detector:
    detector = request.app.state.detector
    if detector is None:
        raise HTTPException(503, "No trained detector is loaded. Train the models.")
    return detector


DetectorDep = Annotated[Detector, Depends(get_detector)]


def prepare(detector: FlowModel, flows: list):
    try:
        return detector.prepare(flows)
    except MissingFeaturesError as error:
        raise HTTPException(422, str(error)) from error


# These are plain functions, so FastAPI runs them in worker threads and the
# prediction does not block other requests.
@router.post("/predict")
def predict(
    flow: FlowFeatures,
    detector: DetectorDep,
    history: HistoryDep,
    origin: Origin = "manual",
) -> PredictionResponse:
    """Decide whether one flow is an attack, and which type. The verdict is stored."""
    verdict = detector.predict(prepare(detector, [flow]))[0]
    return PredictionResponse(
        **verdict.model_dump(),
        detector=detector.name,
        threshold=detector.threshold,
        stored=history.record(
            [flow], [verdict], detector.name, detector.threshold, origin
        ),
    )


@router.post("/predict/batch")
def predict_batch(
    request: BatchRequest,
    detector: DetectorDep,
    history: HistoryDep,
    origin: Origin = "manual",
) -> BatchResponse:
    """Judge and store up to 1,000 flows, in the order they were sent."""
    predictions = detector.predict(prepare(detector, request.flows))
    types = Counter(p.attack_type for p in predictions if p.is_attack)
    return BatchResponse(
        detector=detector.name,
        threshold=detector.threshold,
        flows=len(predictions),
        attacks=types.total(),
        attacks_by_type=dict(types.most_common()),
        stored=history.record(
            request.flows, predictions, detector.name, detector.threshold, origin
        ),
        predictions=predictions,
    )


@router.post("/explain")
def explain(
    flow: FlowFeatures,
    detector: DetectorDep,
    top: Annotated[int, Query(ge=1, le=39)] = 5,
) -> ExplanationResponse:
    """Predict one flow and show what drove the verdict (SHAP). Nothing is stored."""
    frame = prepare(detector, [flow])
    verdict = detector.predict(frame)[0]
    try:
        reasons = detector.explain(frame, verdict, top)
    except ExplanationUnavailableError as error:
        raise HTTPException(501, str(error)) from error
    shown = sum(c["shap"] for c in reasons["contributions"])
    return ExplanationResponse(
        prediction=PredictionResponse(
            **verdict.model_dump(),
            detector=detector.name,
            threshold=detector.threshold,
            stored=False,
        ),
        explained_class=reasons["predicted_class"],
        base_score=reasons["base_score"],
        raw_score=reasons["raw_score"],
        contributions=reasons["contributions"],
        other_features_shap=reasons["raw_score"] - reasons["base_score"] - shown,
        note=NOTE,
    )
