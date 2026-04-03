"""Gate.io announcement scraper."""
import httpx
from parsel import Selector
from .base import BaseScraper
from typing import List, Dict, Any

GATEIO_ANNOUNCEMENT_URL = "https://www.gate.io/announcements/newlisted"


class GateIOScraper(BaseScraper):
    """Scraper for Gate.io new listing announcements."""

    def __init__(
        self,
        url: str = GATEIO_ANNOUNCEMENT_URL,
        *,
        api_key: str | None = None,
        api_secret: str | None = None,
    ):
        self.url = url
        # v4 Key/Secret：当前抓取仍走公开网页；密钥由 `get_config()` 注入，便于后续接入签名 REST 或限额档位
        self._api_key = (api_key or "").strip() or None
        self._api_secret = (api_secret or "").strip() or None

    async def fetch(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
        sel = Selector(text=resp.text)
        items = []
        for el in sel.css("a[href*='/announcements/article/']"):
            href = el.css("::attr(href)").get()
            title = "".join(el.css("::text").getall()).strip()
            if href and title and len(title) > 10:
                if "list" not in title.lower() and "launch" not in title.lower():
                    continue
                if "delist" in title.lower():
                    continue
                full_url = (
                    href
                    if href.startswith("http")
                    else f"https://www.gate.io{href}"
                )
                items.append({"url": full_url, "title": title})
        seen = set()
        unique = []
        for item in items:
            if item["url"] not in seen:
                seen.add(item["url"])
                unique.append(item)
        return unique
