"""Unified exchange announcement models."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class EventType(str, Enum):
    """Standard announcement event types."""

    SPOT_LISTING = "spot_listing"          # 新币/币对上线
    SPOT_DELISTING = "spot_delisting"     # 币对下线
    FUTURES_LISTING = "futures_listing"    # 合约上线
    FUTURES_DELISTING = "futures_delisting"  # 合约下线


@dataclass
class ExchangeAnnouncement:
    """
    Unified structure for exchange announcements.
    统一的新币上线、币对下线、合约上线、合约下线标准结构。
    """

    exchange: str
    event_type: EventType
    url: str
    published_at: str
    raw_title: str

    # 新币/币对: 代币符号 (e.g., BTC, XXX)
    token: Optional[str] = None
    # 交易对/合约符号 (e.g., BTCUSDT, BTC/USDT)
    symbol: Optional[str] = None
    # 合约类型: perpetual, quarterly, etc.
    contract_type: Optional[str] = None
    # 下线生效时间 (delisting)
    effective_at: Optional[str] = None

    def to_legacy_announcement(self) -> "Announcement":
        """Convert to legacy Announcement for backward compat (spot_listing only)."""
        return Announcement(
            exchange=self.exchange,
            token=self.token or self.symbol or "",
            listing_type=self.event_type.value,
            url=self.url,
            published_at=self.published_at,
            raw_title=self.raw_title,
        )


@dataclass
class Announcement:
    """Legacy model - use ExchangeAnnouncement for new code."""

    exchange: str
    token: str
    listing_type: str
    url: str
    published_at: str
    raw_title: Optional[str] = None
