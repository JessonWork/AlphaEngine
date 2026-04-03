"""Binance announcement fetcher (CMS API).

Binance 前端公告页对非浏览器常见 202 + 空壳 HTML，导致纯 HTML 抓取为 0 条。
公开 CMS 接口可稳定拿到「New Cryptocurrency Listing」目录下的文章列表。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx

from .base import BaseScraper

# 公开接口，与官网公告列表同源数据（type=1, pageNo/pageSize）
BINANCE_CMS_LIST_URL = (
    "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
)

# 与浏览器一致的请求头，降低被拦概率
_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "clienttype": "web",
}

# 历史 HTML 抓取使用的「新币上线」分区 ID；若接口结构调整可再降级用目录名匹配
_NEW_LISTING_CATALOG_ID = 48


class BinanceScraper(BaseScraper):
    """Fetch new-listing style announcements via Binance composite CMS API."""

    def __init__(
        self,
        api_url: str = BINANCE_CMS_LIST_URL,
        catalog_id: int | None = _NEW_LISTING_CATALOG_ID,
        page_size: int = 50,
    ):
        self.api_url = api_url
        self.catalog_id = catalog_id
        self.page_size = page_size

    def _articles_from_payload(self, data: dict) -> List[Dict[str, Any]]:
        inner = data.get("data") if isinstance(data.get("data"), dict) else {}
        catalogs = inner.get("catalogs")
        if not isinstance(catalogs, list):
            return []

        picked: List[Dict[str, Any]] = []
        if self.catalog_id is not None:
            for cat in catalogs:
                if not isinstance(cat, dict):
                    continue
                if cat.get("catalogId") == self.catalog_id:
                    arts = cat.get("articles")
                    if isinstance(arts, list):
                        picked.extend(arts)
                    break

        if not picked:
            for cat in catalogs:
                if not isinstance(cat, dict):
                    continue
                name = (cat.get("catalogName") or "").lower()
                if "listing" in name or "new cryptocurrency" in name:
                    arts = cat.get("articles")
                    if isinstance(arts, list):
                        picked.extend(arts)
                        break

        if not picked and catalogs and isinstance(catalogs[0], dict):
            arts = catalogs[0].get("articles")
            if isinstance(arts, list):
                picked = arts

        return [a for a in picked if isinstance(a, dict)]

    @staticmethod
    def _published_iso(release_ms: Any) -> str:
        try:
            ms = int(release_ms)
        except (TypeError, ValueError):
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    async def fetch(self) -> List[Dict[str, Any]]:
        params = {"type": "1", "pageNo": "1", "pageSize": str(self.page_size)}
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=15.0,
            headers=_DEFAULT_HEADERS,
        ) as client:
            resp = await client.get(self.api_url, params=params)
            resp.raise_for_status()
            data = resp.json()

        if not isinstance(data, dict) or not data.get("success"):
            return []

        items: List[Dict[str, Any]] = []
        for art in self._articles_from_payload(data):
            code = (art.get("code") or "").strip()
            title = (art.get("title") or "").strip()
            if not code or not title or len(title) < 10:
                continue
            url = f"https://www.binance.com/en/support/announcement/{code}"
            items.append(
                {
                    "url": url,
                    "title": title,
                    "published_at": self._published_iso(art.get("releaseDate")),
                }
            )

        seen: set[str] = set()
        unique: List[Dict[str, Any]] = []
        for item in items:
            u = item["url"]
            if u not in seen:
                seen.add(u)
                unique.append(item)
        return unique
