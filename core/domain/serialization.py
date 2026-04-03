"""Domain objects → JSON-friendly dicts for persistence / API."""
from __future__ import annotations

from typing import Any

from .execution_plan import ExecutionPlan
from .risk import RiskVerdict


def risk_verdict_to_plain(v: RiskVerdict) -> dict[str, Any]:
    return {
        "decision": v.decision.value,
        "approved": v.approved,
        "adjustments": dict(v.adjustments),
        "reasons": list(v.reasons),
    }


def execution_plan_to_plain(p: ExecutionPlan) -> dict[str, Any]:
    return {
        "execution_plan_id": p.execution_plan_id,
        "parent_intent_id": p.parent_intent_id,
        "execution_style": p.execution_style,
        "routes": [
            {"venue": r.venue, "allocation_pct": r.allocation_pct} for r in p.routes
        ],
        "child_orders": [
            {
                "sequence": c.sequence,
                "type": c.type,
                "size": c.size,
                "price": c.price,
            }
            for c in p.child_orders
        ],
        "fallback": dict(p.fallback),
    }
