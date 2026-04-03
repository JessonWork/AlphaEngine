"""由 `execution_intents` 行构造 `StrategyIntentSpec`（执行规划 / 风控入口）。"""
from __future__ import annotations

from typing import Any

from ..domain import StrategyIntentSpec


def _estimate_notional_usd(quantity: str, symbol: str) -> float:
    """粗估美元名义（无行情时占位；真实系统应接入价格与账户本位）。"""
    raw = (quantity or "").strip()
    try:
        q = abs(float(raw))
    except ValueError:
        return 1_000.0
    sym = (symbol or "").upper()
    if q <= 0:
        return 1_000.0
    if "BTC" in sym:
        return max(100.0, q * 50_000.0)
    if "ETH" in sym:
        return max(100.0, q * 3_000.0)
    return max(100.0, q * 100.0)


def strategy_intent_from_execution_row(row: dict[str, Any]) -> StrategyIntentSpec:
    iid = int(row.get("id") or 0)
    side = str(row.get("side") or "").strip().lower()
    sym = str(row.get("symbol") or "").strip()
    ex = str(row.get("exchange") or "").strip()
    qty = str(row.get("quantity") or "").strip()
    n = _estimate_notional_usd(qty, sym)
    action = f"open_{side}" if side in ("buy", "sell") else "open_buy"
    return StrategyIntentSpec(
        intent_id=str(iid),
        strategy_type="api_execution_intent_v1",
        action=action,
        symbol=sym,
        position_sizing={
            "notional_usd": n,
            "max_notional_usd": n * 1.4,
            "quantity_raw": qty,
        },
        entry={"mode": "api_intent", "side": side},
        exit_={},
        constraints={
            "max_slippage_bps": 80,
            "venue": ex.lower() if ex else "",
        },
        explanation=[f"source=execution_intents id={iid}"],
    )
