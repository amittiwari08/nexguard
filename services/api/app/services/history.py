"""Store every verdict, so that past detections can be reviewed.

SQLite needs no setup and is the default. NEXGUARD_DATABASE_URL can name another
database that SQLAlchemy supports.
"""

import logging
from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    Engine,
    String,
    case,
    create_engine,
    func,
    insert,
    select,
)
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core.config import Settings
from app.schemas.history import DetectionRecord, DetectionSummary
from app.schemas.predictions import Prediction

logger = logging.getLogger("nexguard.history")

# Flow details worth keeping for an analyst; the other features are not stored.
STORED_FEATURES = ("proto", "service", "state", "dur", "sbytes", "dbytes")


class Base(DeclarativeBase):
    pass


class Detection(Base):
    __tablename__ = "detections"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    origin: Mapped[str] = mapped_column(String(16), index=True)
    detector: Mapped[str] = mapped_column(String(64))
    is_attack: Mapped[bool] = mapped_column(index=True)
    attack_type: Mapped[str | None] = mapped_column(String(32))
    attack_probability: Mapped[float]
    threshold: Mapped[float]
    proto: Mapped[str] = mapped_column(String(32))
    service: Mapped[str] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(32))
    dur: Mapped[float]
    sbytes: Mapped[float]
    dbytes: Mapped[float]


def _as_utc(moment: datetime) -> datetime:
    # SQLite returns times without a zone; everything is written in UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


class DetectionHistory:
    def __init__(self, engine: Engine):
        self.engine = engine
        Base.metadata.create_all(engine)

    def record(
        self,
        flows: list,
        predictions: list[Prediction],
        detector: str,
        threshold: float,
        origin: str,
    ) -> bool:
        """Save verdicts. A database problem must not hide the verdict itself."""
        now = datetime.now(UTC)
        rows = [
            {name: getattr(flow, name) for name in STORED_FEATURES}
            | {
                "created_at": now,
                "origin": origin,
                "detector": detector,
                "threshold": threshold,
                "is_attack": verdict.is_attack,
                "attack_type": verdict.attack_type,
                "attack_probability": verdict.attack_probability,
            }
            for flow, verdict in zip(flows, predictions, strict=True)
        ]
        try:
            with Session(self.engine) as session, session.begin():
                session.execute(insert(Detection), rows)
        except SQLAlchemyError:
            logger.exception("Could not store %d detections", len(rows))
            return False
        return True

    def page(
        self,
        limit: int,
        before_id: int | None = None,
        attacks_only: bool = False,
        attack_type: str | None = None,
        origin: str | None = None,
    ) -> list[DetectionRecord]:
        """Return the newest matching records first."""
        query = select(Detection).order_by(Detection.id.desc()).limit(limit)
        # Paging by id stays correct while new detections keep arriving.
        if before_id is not None:
            query = query.where(Detection.id < before_id)
        if attacks_only:
            query = query.where(Detection.is_attack)
        if attack_type is not None:
            query = query.where(Detection.attack_type == attack_type)
        if origin is not None:
            query = query.where(Detection.origin == origin)
        with Session(self.engine) as session:
            records = [
                DetectionRecord.model_validate(row) for row in session.scalars(query)
            ]
        for record in records:
            record.created_at = _as_utc(record.created_at)
        return records

    def summary(self, origin: str | None = None) -> DetectionSummary:
        matches = [Detection.origin == origin] if origin is not None else []
        totals = select(
            func.count(),
            func.coalesce(func.sum(case((Detection.is_attack, 1), else_=0)), 0),
            func.min(Detection.created_at),
            func.max(Detection.created_at),
        ).where(*matches)
        by_type = (
            select(Detection.attack_type, func.count())
            .where(Detection.is_attack, *matches)
            .group_by(Detection.attack_type)
            .order_by(func.count().desc(), Detection.attack_type)
        )
        with Session(self.engine) as session:
            flows, attacks, first, last = session.execute(totals).one()
            types = {name: count for name, count in session.execute(by_type)}
        return DetectionSummary(
            flows=flows,
            attacks=attacks,
            attacks_by_type=types,
            first_at=_as_utc(first) if first else None,
            last_at=_as_utc(last) if last else None,
        )


def loggable(url: str) -> str:
    """Return a database address without its password."""
    return make_url(url).render_as_string(hide_password=True)


def open_history(settings: Settings) -> DetectionHistory:
    url = settings.database_url
    if url is None:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{(settings.data_dir / 'nexguard.db').as_posix()}"
    # The check replaces connections that broke, for example in a database restart.
    engine = create_engine(url, pool_pre_ping=True)
    logger.info("Detection history: %s", loggable(url))
    return DetectionHistory(engine)
