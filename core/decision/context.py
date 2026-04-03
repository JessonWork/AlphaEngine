"""Context Assembly Layer: 将配置与机会引用装配为 DecisionContext。"""
from __future__ import annotations

from typing import Any

from ..domain import DecisionContext
from ..risk.validators.delivery_outlook import build_execution_path_outlook


def assemble_decision_context(
    *,
    opportunity_ref: str,
    cfg: dict[str, Any],
    user_profile: dict[str, Any] | None = None,
    account_snapshot: dict[str, Any] | None = None,
    market_regime: dict[str, Any] | None = None,
) -> DecisionContext:
    exo = build_execution_path_outlook()
    sys_health = {
        "execution_mode": exo.mode,
        "live_orders_allowed": exo.live_orders_allowed,
        "intent_api_path": exo.intent_api_path,
    }
    return DecisionContext(
        opportunity_ref=opportunity_ref,
        user_profile=dict(user_profile or {}),
        account_snapshot=dict(account_snapshot or {}),
        market_regime=dict(market_regime or {}),
        system_health=sys_health,
    )
