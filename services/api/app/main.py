"""NexGuard API entry point: assembles settings, middleware and routers."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import analysis, health, history, ingestion, models, predictions, replay
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.services.anomaly import AnomalyDetector
from app.services.detector import Detector
from app.services.forecaster import load_forecaster
from app.services.history import open_history
from app.services.model_store import ReportMissingError, load_store
from app.services.replay import ReplaySource


async def report_missing(request: Request, error: ReportMissingError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=503)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Loading once at startup keeps every request fast.
        app.state.model_store = load_store(settings)
        loaded = app.state.model_store.loaded
        name = settings.detector_model
        app.state.detector = Detector(name, loaded[name]) if name in loaded else None
        name = settings.anomaly_model
        app.state.anomaly_detector = (
            AnomalyDetector(name, loaded[name]) if name in loaded else None
        )
        app.state.forecaster = load_forecaster(settings.data_dir / "models")
        app.state.history = open_history(settings)
        app.state.replay = ReplaySource(settings.data_dir / "processed" / "unsw-nb15")
        yield
        app.state.history.engine.dispose()

    app = FastAPI(
        lifespan=lifespan,
        title=settings.app_name,
        description="Network traffic ingestion and intrusion detection models.",
        version=settings.app_version,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(ingestion.router)
    app.include_router(models.router)
    app.include_router(models.reports_router)
    app.include_router(predictions.router)
    app.include_router(analysis.router)
    app.include_router(history.router)
    app.include_router(replay.router)
    app.add_exception_handler(ReportMissingError, report_missing)
    return app


app = create_app()
