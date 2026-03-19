"""Binance announcement scraper."""
import httpx
from parsel import Selector
from .base import BaseScraper
from typing import List, Dict, Any

BINANCE_ANNOUNCEMENT_URL = (
    "https://www.binance.com/en/support/announcement/new-cryptocurrency-listing?c=48&navId=48"
)


class BinanceScraper(BaseScraper):
    """Scraper for Binance new cryptocurrency listing announcements."""

    def __init__(self, url: str = BINANCE_ANNOUNCEMENT_URL):
        self.url = url

    async def fetch(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
        sel = Selector(text=resp.text)
        items = []
        # Multiple selectors for resilience to page structure changes
        for el in sel.css("a[href*='/support/announcement/']"):
            href = el.css("::attr(href)").get()
            title = "".join(el.css("::text").getall()).strip()
            if href and title and len(title) > 10:
                full_url = (
                    href
                    if href.startswith("http")
                    else f"https://www.binance.com{href}"
                )
                items.append({"url": full_url, "title": title})
        # Deduplicate by url
        seen = set()
        unique = []
        for item in items:
            if item["url"] not in seen:
                seen.add(item["url"])
                unique.append(item)
        return unique
