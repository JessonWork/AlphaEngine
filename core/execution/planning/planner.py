"""由意图 + 风控结果生成执行计划（首期：单所分层限价 + fallback 草案）。"""
from __future__ import annotations

from typing import Any
from ulid import ULID

from ...domain import (
    ChildOrderSpec,
    ExecutionPlan,
    RiskVerdict,
    RouteSlice,
    StrategyIntentSpec,
)


def build_execution_plan(
    spec: StrategyIntentSpec,
    verdict: RiskVerdict,
    *,
    primary_venue: str,
) -> ExecutionPlan | None:
    if not verdict.approved:
        return None

    routes = [RouteSlice(venue=primary_venue, allocation_pct=1.0)]
    sizing = dict(spec.position_sizing)
    if verdict.adjustments.get("position_sizing"):
        sizing.update(dict(verdict.adjustments["position_sizing"]))

    notional = float(sizing.get("notional_usd") or 0)
    # 占位体量：按美元 notion 生成两支子单（真实系统应接入报价换算 size）
    slice_usd = max(min(notional / 2, notional), 1.0)
    child_orders: list[ChildOrderSpec] = [
        ChildOrderSpec(sequence=1, type="limit", size=slice_usd, price=None),
        ChildOrderSpec(sequence=2, type="limit", size=slice_usd, price=None),
    ]

    cons = dict(spec.constraints)
    if verdict.adjustments.get("constraints"):
        cons.update(dict(verdict.adjustments["constraints"]))

    fallback: dict[str, Any] = {
        "condition": "fill_ratio_below_40pct_in_20s",
        "action": "switch_to_market_with_slippage_cap",
        "max_slippage_bps": int(cons.get("max_slippage_bps") or 50),
    }
    if cons.get("order_type") == "limit_only":
        fallback["action"] = "widen_limit_then_cancel"

    style = "layered_limits"
    if cons.get("order_type") == "limit_only":
        style = "layered_limits_only"

    return ExecutionPlan(
        execution_plan_id=f"ep_{ULID()}",
        parent_intent_id=spec.intent_id,
        execution_style=style,
        routes=routes,
        child_orders=child_orders,
        fallback=fallback,
    )
