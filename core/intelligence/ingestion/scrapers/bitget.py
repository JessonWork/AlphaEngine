"""Bitget announcement scraper."""
import httpx
from parsel import Selector
from .base import BaseScraper
from typing import List, Dict, Any

BITGET_ANNOUNCEMENT_URL = (
    "https://www.bitget.fit/support/sections/5955813039257/11"
)


class BitgetScraper(BaseScraper):
    """Scraper for Bitget new listing announcements."""

    def __init__(self, url: str = BITGET_ANNOUNCEMENT_URL):
        self.url = url

    async def fetch(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
        sel = Selector(text=resp.text)
        items = []
        for el in sel.css("a[href*='/support/articles/']"):
            href = el.css("::attr(href)").get()
            title = "".join(el.css("::text").getall()).strip()
            if href and title and len(title) > 15:
                if "list" not in title.lower() and "listing" not in title.lower():
                    continue
                if "delist" in title.lower() or "postponement" in title.lower():
                    continue
                full_url = (
                    href
                    if href.startswith("http")
                    else f"https://www.bitget.fit{href}"
                )
                items.append({"url": full_url, "title": title})
        seen = set()
        unique = []
        for item in items:
            if item["url"] not in seen:
                seen.add(item["url"])
                unique.append(item)
        return unique
