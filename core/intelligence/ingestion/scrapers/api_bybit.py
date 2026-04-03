"""Bybit announcement fetcher via official API."""
from datetime import datetime, timezone

import httpx
from typing import Any, Dict, List

BYBIT_API_URL = "https://api.bybit.com/v5/announcements/index"


class BybitAPIFetcher:
    """Fetch Bybit new crypto listings via official API (no scraping)."""

    def __init__(self, url: str = BYBIT_API_URL, locale: str = "en-US"):
        self.url = url
        self.locale = locale

    async def fetch(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(
                self.url,
                params={"locale": self.locale, "type": "new_crypto", "limit": 50},
            )
            resp.raise_for_status()
        data = resp.json()
        if data.get("retCode") != 0:
            return []
        result = data.get("result", {})
        raw_list = result.get("list", [])
        items = []
        for r in raw_list:
            ts = r.get("dateTimestamp") or r.get("publishTime") or 0
            published_at = (
                datetime.fromtimestamp(ts / 1000, tz=timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
                if ts
                else ""
            )
            items.append(
                {
                    "url": r.get("url", ""),
                    "title": r.get("title", ""),
                    "published_at": published_at,
                }
            )
        return items
