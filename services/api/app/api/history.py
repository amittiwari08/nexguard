"""Stored detection history endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.schemas.history import DetectionPage, DetectionSummary, Origin
from app.services.history import DetectionHistory

router = APIRouter(prefix="/api/v1/detections", tags=["history"])


def get_history(request: Request) -> DetectionHistory:
    return request.app.state.history


HistoryDep = Annotated[DetectionHistory, Depends(get_history)]


@router.get("")
def list_detections(
    history: HistoryDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    before_id: Annotated[int | None, Query(ge=1)] = None,
    attacks_only: bool = False,
    attack_type: Annotated[str | None, Query(max_length=32)] = None,
    origin: Origin | None = None,
) -> DetectionPage:
    """List stored verdicts, newest first."""
    # One extra record shows whether another page exists.
    items = history.page(limit + 1, before_id, attacks_only, attack_type, origin)
    more = len(items) > limit
    items = items[:limit]
    return DetectionPage(items=items, next_before_id=items[-1].id if more else None)


@router.get("/summary")
def summarise_detections(
    history: HistoryDep, origin: Origin | None = None
) -> DetectionSummary:
    """Count stored verdicts and attacks by type."""
    return history.summary(origin)
