"""Response contracts for stored detections."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

# "replay" marks recorded dataset traffic, so it is never mistaken for live traffic.
Origin = Literal["manual", "replay"]


class DetectionRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    origin: Origin
    detector: str
    is_attack: bool
    attack_type: str | None
    attack_probability: float
    threshold: float
    proto: str
    service: str
    state: str
    dur: float
    sbytes: float
    dbytes: float


class DetectionPage(BaseModel):
    items: list[DetectionRecord]
    # Pass as before_id to get the next page; None on the last page.
    next_before_id: int | None


class DetectionSummary(BaseModel):
    flows: int
    attacks: int
    attacks_by_type: dict[str, int]
    first_at: datetime | None
    last_at: datetime | None
