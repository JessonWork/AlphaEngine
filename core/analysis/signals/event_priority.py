"""Priority tier (S/A/B/C) for instant push — deterministic, no LLM."""
from __future__ import annotations

from ...intelligence.normalization.models import EventType, ExchangeAnnouncement

# 与 storage / pipeline FETCHERS 标签一致
MAIN_EXCHANGES = frozenset({"Binance", "OKX", "Bybit"})
SECONDARY_EXCHANGES = frozenset({"Bitget", "Gate.io", "Huobi"})


def exchange_instant_priority_tier(ann: ExchangeAnnouncement) -> str:
    """
    交易所公告即时推送档位（仅用于是否发 Telegram 即时消息，不妨碍入库/Webhook/日报）。

    - **S**：主所现货上/下架（市场关注面最大）
    - **A**：主所合约上/下架
    - **B**：次所现货或合约
    - **C**：未知所或其它（默认仅日报/Webhook）
    """
    ex = ann.exchange
    et = ann.event_type
    if ex in MAIN_EXCHANGES:
        if et in (EventType.SPOT_LISTING, EventType.SPOT_DELISTING):
            return "S"
        if et in (EventType.FUTURES_LISTING, EventType.FUTURES_DELISTING):
            return "A"
    if ex in SECONDARY_EXCHANGES:
        if et in (
            EventType.SPOT_LISTING,
            EventType.SPOT_DELISTING,
            EventType.FUTURES_LISTING,
            EventType.FUTURES_DELISTING,
        ):
            return "B"
    return "C"
