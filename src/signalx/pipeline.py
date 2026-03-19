"""Scrape-parse-push pipeline for new listing alerts."""
from .scrapers.binance import BinanceScraper
from .scrapers.okx import OKXScraper
from .scrapers.bybit import BybitScraper
from .parser import parse_listing_from_item
from .storage import Storage
from .bot import NotificationBot

SCRAPERS = [
    ("Binance", BinanceScraper()),
    ("OKX", OKXScraper()),
    ("Bybit", BybitScraper()),
]


async def run_pipeline(storage: Storage, bot: NotificationBot):
    """Fetch announcements from all exchanges, parse, save, and push to subscribers."""
    for exchange, scraper in SCRAPERS:
        try:
            items = await scraper.fetch()
        except Exception:
            continue
        for item in items:
            ann = parse_listing_from_item(exchange, item)
            if ann and storage.save_announcement(ann):
                for sub in bot.get_subscribers():
                    await bot.send_alert(sub["chat_id"], ann)
