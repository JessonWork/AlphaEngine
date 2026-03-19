"""Scheduler for periodic scraping and push pipeline."""
import asyncio
from apscheduler.schedulers.background import BackgroundScheduler
from .config import get_config
from .storage import Storage
from .bot import NotificationBot
from .pipeline import run_pipeline


def start_scheduler():
    """Start the scheduler and return (scheduler, bot) for further use."""
    cfg = get_config()
    storage = Storage(cfg["db_path"])
    storage.init_db()
    bot = NotificationBot(cfg["telegram_bot_token"], storage)
    scheduler = BackgroundScheduler()

    def job():
        asyncio.run(run_pipeline(storage, bot))

    scheduler.add_job(
        job,
        "interval",
        minutes=cfg["scrape_interval_minutes"],
    )
    scheduler.start()
    return scheduler, bot
