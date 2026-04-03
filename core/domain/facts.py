"""Fact envelope: standardized fact for Fabric output / Event Store."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class FactEnvelope:
    fact_id: str
    fact_type: str
    source: str
    event_time: datetime | None
    ingest_time: datetime
    entities: dict[str, Any]
    payload: dict[str, Any]
    confidence: float
    version: int = 1
    status: str = "active"
