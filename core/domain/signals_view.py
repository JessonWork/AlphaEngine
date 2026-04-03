"""Actionable signal view post fusion (Signal Layer output shape)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ActionableSignalView:
    signal_id: str
    asset: str
    direction: str
    strength: float
    confidence: float
    urgency: str
    valid_window_sec: int
    drivers: tuple[str, ...] = field(default_factory=tuple)
    risks: tuple[str, ...] = field(default_factory=tuple)
    evidence: dict[str, Any] = field(default_factory=dict)
