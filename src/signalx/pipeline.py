"""Scrape-parse-push pipeline for new listing alerts."""
from .scrapers.binance import BinanceScraper
from .parser import parse_listing_from_item
from .storage import Storage
from .bot import NotificationBot


async def run_pipeline(storage: Storage, bot: NotificationBot):
    """Fetch announcements, parse, save, and push to subscribers."""
    scraper = BinanceScraper()
    items = await scraper.fetch()
    for item in items:
        ann = parse_listing_from_item("Binance", item)
        if ann and storage.save_announcement(ann):
            for sub in bot.get_subscribers():
                await bot.send_alert(sub["chat_id"], ann)
