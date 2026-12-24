"""Service information and health endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.ingestion import HealthResponse, ServiceInfo

router = APIRouter(tags=["health"])


@router.get("/")
async def root(settings: Annotated[Settings, Depends(get_settings)]) -> ServiceInfo:
    return ServiceInfo(
        name=settings.app_name, status="running", version=settings.app_version
    )


@router.get("/api/v1/health")
async def health_check(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="nexguard-api",
        version=settings.app_version,
        message="NexGuard backend is running.",
    )
