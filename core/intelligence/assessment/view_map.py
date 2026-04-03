"""情报评估 → ``ActionableSignalView``（002）。"""
from __future__ import annotations

from typing import Any, TYPE_CHECKING

from ...domain.signals_view import ActionableSignalView

if TYPE_CHECKING:
    from ..normalization.models import ExchangeAnnouncement


def actionable_signal_view_from_exchange_listing(
    *,
    exchange_signal_id: int,
    ann: ExchangeAnnouncement,
    engine_block: dict[str, Any],
    fusion_block: dict[str, Any] | None,
    priority_tier: str,
    intelligence_assessment_id: int | None = None,
    assessment_confidence: float | None = None,
) -> ActionableSignalView:
    sym = (ann.symbol or ann.token or "UNKNOWN").upper()
    direction = "long" if "listing" in ann.event_type.value else "neutral"
    score_v = engine_block.get("score")
    strength = (
        min(1.0, max(0.0, float(score_v) / 100.0))
        if isinstance(score_v, (int, float))
        else 0.7
    )
    if assessment_confidence is not None:
        confidence = max(0.0, min(1.0, float(assessment_confidence)))
    else:
        confidence = 0.75
    urgency = "high" if priority_tier in ("S", "A") else "medium"
    evidence: dict[str, Any] = {
        "engine_block": engine_block,
        "fusion": fusion_block,
    }
    if intelligence_assessment_id is not None:
        evidence["intelligence_assessment_id"] = intelligence_assessment_id
    return ActionableSignalView(
        signal_id=f"ex_sig:{exchange_signal_id}",
        asset=sym,
        direction=direction,
        strength=strength,
        confidence=confidence,
        urgency=urgency,
        valid_window_sec=600,
        drivers=("listing_event", "exchange_engine"),
        risks=(),
        evidence=evidence,
    )
