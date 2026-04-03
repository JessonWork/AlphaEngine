"""
Risk Decision Engine：合规/账户/市场/执行/模型五类横截面入口（逐步加厚）。

当前实现：与全局执行策略、投递 outlook 对齐；规模/滑点可修正（Amend）。
"""
from __future__ import annotations

from typing import Any

from ...domain import DecisionContext, RiskVerdict, StrategyIntentSpec
from ..rules.policy import live_trading_allowed


def evaluate_strategy_intent(
    spec: StrategyIntentSpec,
    ctx: DecisionContext,
    *,
    market_depth_ok: bool = True,
) -> RiskVerdict:
    """
    对策略意图做裁决。未通过 live trading 或深度不足时降级规模或限价偏好。
    """
    reasons: list[str] = []
    if not live_trading_allowed():
        reasons.append("live_trading_disabled_global_policy")
        adj = dict(spec.constraints)
        adj["order_type"] = "limit_only"
        adj["max_slippage_bps"] = min(int(adj.get("max_slippage_bps") or 80), 30)
        ps = dict(spec.position_sizing)
        n = float(ps.get("notional_usd") or 0)
        ps["notional_usd"] = min(n, 1_000.0) if n > 0 else 1_000.0
        return RiskVerdict.amend(
            {
                "constraints": adj,
                "position_sizing": ps,
            },
            reasons=tuple(reasons),
        )

    if not market_depth_ok:
        return RiskVerdict.amend(
            {
                "position_sizing": _scale_notional(spec.position_sizing, 0.35),
                "constraints": {**spec.constraints, "order_type": "limit_only"},
            },
            reasons=("orderbook_depth_below_gate",),
        )

    return RiskVerdict.approve()


def _scale_notional(pos: dict[str, Any], factor: float) -> dict[str, Any]:
    out = dict(pos)
    try:
        n = float(out.get("notional_usd") or 0)
        if n > 0:
            out["notional_usd"] = round(n * factor, 2)
        mx = out.get("max_notional_usd")
        if mx is not None and float(mx) > 0:
            out["max_notional_usd"] = round(float(mx) * factor, 2)
    except (TypeError, ValueError):
        pass
    return out
