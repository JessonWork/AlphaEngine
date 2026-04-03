"""Strategy Layer: 由信号视图生成策略意图草案（可读对象，非 API INTENT 行）。"""
from __future__ import annotations

from typing import Any
from ulid import ULID

from ..domain import ActionableSignalView, DecisionContext, StrategyIntentSpec


def listing_intent_from_signal(
    sig: ActionableSignalView,
    ctx: DecisionContext,
    *,
    venue: str,
    notional_usd: float = 5_000.0,
) -> StrategyIntentSpec:
    """列表示例：由上新信号生成可审计的意图说明（默认不下实单）。"""
    _ = ctx  # 预留：按用户画像裁剪规模/方向
    side = "buy" if sig.direction == "long" else "sell"
    return StrategyIntentSpec(
        intent_id=f"intent_{ULID()}",
        strategy_type="event_driven_momentum",
        action=f"open_{side}",
        symbol=sig.asset,
        position_sizing={
            "notional_usd": notional_usd,
            "max_notional_usd": notional_usd * 1.4,
        },
        entry={"mode": "range", "notes": "dispatch_via_execution_planner"},
        exit_={"stop_loss_pct": 0.05, "take_profit_pct": 0.12},
        constraints={
            "max_slippage_bps": 80,
            "venue": venue,
        },
        explanation=[
            f"drivers={list(sig.drivers)}",
            f"urgency={sig.urgency}",
        ],
    )
