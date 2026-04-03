"""Announcement parser - unified support for spot/futures listing and delisting."""
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .models import EventType, ExchangeAnnouncement

# Spot listing patterns
LISTING_PATTERNS = [
    r"will list (\w+)\s*\((\w+)\)",
    r"will list (\w+)\s+\((\w+)\)",
    r"lists? (\w+)\s*\((\w+)\)",
    r"listing\s+(\w+)\s*\((\w+)\)",
    r"launch (\w+)/\w+",  # OKX/Gate: launch X/USD
    r"list (\w+)\s*\((\w+)\)",  # Bitget
]

# Delisting patterns: extract symbol/token
DELISTING_PATTERNS = [
    r"delist(?:ing)?\s+(?:of\s+)?(\w+)(?:usdt|/usdt)?",
    r"delisting\s+of\s+(\w+)",
    r"(\w+)(?:usdt|/usdt)\s+(?:perpetual\s+)?contract",
]

# Futures/contract patterns
FUTURES_KEYWORDS = ["perpetual", "futures", "contract", "margin"]

IGNORE_KEYWORDS = [
    "maintenance",
    "upgrade",
    "api",
    "notice",
    "update",
    "schedule",
    "fee",
    "withdraw",
]


def _classify_event_type(title: str) -> Optional[EventType]:
    """Classify raw title into event type."""
    t = title.lower()
    is_delisting = "delist" in t or "delisting" in t
    is_futures = any(kw in t for kw in FUTURES_KEYWORDS)

    if is_delisting:
        return EventType.FUTURES_DELISTING if is_futures else EventType.SPOT_DELISTING
    if "list" in t or "launch" in t or "listing" in t:
        return EventType.FUTURES_LISTING if is_futures else EventType.SPOT_LISTING
    return None


def _extract_token_or_symbol(raw_title: str, event_type: EventType) -> Optional[str]:
    """Extract token or symbol from title."""
    title = raw_title
    t = title.lower()
    token = None

    if event_type in (EventType.SPOT_LISTING, EventType.FUTURES_LISTING):
        for pat in LISTING_PATTERNS:
            m = re.search(pat, title, re.I)
            if m:
                token = m.group(2) if m.lastindex >= 2 else m.group(1)
                break
        if not token and "list" in t and "(" in raw_title:
            m2 = re.search(r"\((\w+)\)", raw_title)
            if m2:
                token = m2.group(1)
    else:
        for pat in DELISTING_PATTERNS:
            m = re.search(pat, title, re.I)
            if m:
                token = m.group(1).upper()
                break
        if not token:
            m = re.search(r"(\w+)(?:USDT|/USDT)", raw_title, re.I)
            if m:
                token = m.group(1).upper()

    return token


def parse_announcement_from_item(
    exchange: str, item: Dict[str, Any]
) -> Optional[ExchangeAnnouncement]:
    """
    Parse raw item into ExchangeAnnouncement.
    Supports: spot_listing, spot_delisting, futures_listing, futures_delisting.
    """
    raw_title = item.get("title", "")
    if not raw_title or len(raw_title) < 10:
        return None

    title = raw_title.lower()
    for kw in IGNORE_KEYWORDS:
        if kw in title:
            return None

    event_type = _classify_event_type(raw_title)
    if not event_type:
        return None

    token_or_symbol = _extract_token_or_symbol(raw_title, event_type)
    if not token_or_symbol:
        return None

    published_at = item.get("published_at") or datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    contract_type = None
    if event_type in (EventType.FUTURES_LISTING, EventType.FUTURES_DELISTING):
        if "perpetual" in title:
            contract_type = "perpetual"
        elif "quarterly" in title or "futures" in title:
            contract_type = "futures"

    # Build token/symbol: spot uses token; futures uses symbol (e.g. BTCUSDT)
    token_val = token_or_symbol if event_type in (EventType.SPOT_LISTING, EventType.SPOT_DELISTING) else None
    symbol_val = None
    if event_type in (EventType.FUTURES_LISTING, EventType.FUTURES_DELISTING):
        symbol_val = token_or_symbol if "USDT" in token_or_symbol.upper() or "/" in token_or_symbol else token_or_symbol + "USDT"
    elif event_type == EventType.SPOT_DELISTING:
        symbol_val = token_or_symbol if "USDT" in token_or_symbol.upper() else token_or_symbol + "USDT"

    ann = ExchangeAnnouncement(
        exchange=exchange,
        event_type=event_type,
        url=item.get("url", ""),
        published_at=published_at,
        raw_title=raw_title,
        token=token_val,
        symbol=symbol_val,
        contract_type=contract_type,
    )
    return ann


def parse_listing_from_item(exchange: str, item: Dict[str, Any]) -> Optional[ExchangeAnnouncement]:
    """Alias: parse only spot listing (backward compat). Returns ExchangeAnnouncement."""
    ann = parse_announcement_from_item(exchange, item)
    if ann and ann.event_type == EventType.SPOT_LISTING:
        return ann
    return None
