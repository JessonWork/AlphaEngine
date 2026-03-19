"""Announcement parser and listing filter."""
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .models import Announcement

LISTING_PATTERNS = [
    r"will list (\w+)\s*\((\w+)\)",
    r"will list (\w+)\s+\((\w+)\)",
    r"lists? (\w+)\s*\((\w+)\)",
    r"listing\s+(\w+)\s*\((\w+)\)",
]

IGNORE_KEYWORDS = [
    "maintenance",
    "delist",
    "upgrade",
    "api",
    "notice",
    "update",
    "schedule",
]


def parse_listing_from_item(exchange: str, item: Dict[str, Any]) -> Optional[Announcement]:
    """Parse a raw announcement item into Announcement if it's a new listing."""
    title = (item.get("title") or "").lower()
    for kw in IGNORE_KEYWORDS:
        if kw in title:
            return None
    raw_title = item.get("title", "")
    token = None
    for pat in LISTING_PATTERNS:
        m = re.search(pat, raw_title, re.I)
        if m:
            token = m.group(2)  # symbol in parens
            break
    if not token:
        if "list" in title and "(" in raw_title:
            m2 = re.search(r"\((\w+)\)", raw_title)
            if m2:
                token = m2.group(1)
    if not token:
        return None
    listing_type = "Spot" if "spot" in title or "list" in title else "Listing"
    return Announcement(
        exchange=exchange,
        token=token,
        listing_type=listing_type,
        url=item.get("url", ""),
        published_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        raw_title=raw_title,
    )
