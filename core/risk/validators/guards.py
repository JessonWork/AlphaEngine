"""实盘/报单前置条件（A-4.1）：未确认或未合规则阻断。"""
from __future__ import annotations

from typing import Any

from ..rules.policy import live_trading_allowed


def intent_allows_live_submit(intent_row: dict[str, Any] | None) -> bool:
    """INTENT 已达 ``approved``（或旧库 ``confirmed``）且策略层允许实盘时，才允许对接交易所适配器。"""
    if intent_row is None:
        return False
    st = str(intent_row.get("state") or "").strip().lower()
    if st not in ("approved", "confirmed"):
        return False
    return live_trading_allowed()
