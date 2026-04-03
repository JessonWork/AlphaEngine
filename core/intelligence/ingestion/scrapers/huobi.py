"""HTX (Huobi) announcement scraper."""
import re
import httpx
from parsel import Selector
from .base import BaseScraper
from typing import List, Dict, Any

# 旧版 /support/list?category=1 已 404；公告入口改为多语言 support 首页
HTX_ANNOUNCEMENT_URL = "https://www.htx.com/en-us/support/"
# 文章链接：/support/<数字>（绝对或相对）
_SUPPORT_ARTICLE = re.compile(r"/support/(\d+)", re.I)


def _canonical_support_url(href: str) -> str | None:
    """Normalize to https://www.htx.com/support/<id> for article links."""
    if not href or not href.strip():
        return None
    h = href.strip()
    if h.startswith("//"):
        h = "https:" + h
    if h.startswith("/") and not h.startswith("//"):
        h = f"https://www.htx.com{h}"
    m = _SUPPORT_ARTICLE.search(h)
    if not m:
        return None
    return f"https://www.htx.com/support/{m.group(1)}"


class HuobiScraper(BaseScraper):
    """Scraper for HTX (Huobi) new listing announcements."""

    def __init__(self, url: str = HTX_ANNOUNCEMENT_URL):
        self.url = url

    async def fetch(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
        sel = Selector(text=resp.text)
        items = []
        for el in sel.css("a[href]"):
            href = el.css("::attr(href)").get() or ""
            title = "".join(el.css("::text").getall()).strip()
            if not title or len(title) < 10:
                continue
            full_url = _canonical_support_url(href)
            if not full_url:
                continue
            # 解析器会丢弃无关主题；这里只排除明显非公告短文
            items.append({"url": full_url, "title": title})
        seen = set()
        unique = []
        for item in items:
            if item["url"] not in seen:
                seen.add(item["url"])
                unique.append(item)
        return unique
