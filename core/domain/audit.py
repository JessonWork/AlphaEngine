"""Cross-cutting audit step reference."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class AuditStep:
    phase: str
    detail: str
    ts: datetime
    refs: dict[str, Any] = field(default_factory=dict)
