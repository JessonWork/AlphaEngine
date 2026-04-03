"""Scheduler for periodic scraping and push pipeline."""
import asyncio
import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..delivery.bot import NotificationBot
from ...foundation.config import get_config, log_storage_connection
from ..delivery.digest import run_daily_digest
from .fetchers.geckoterminal import GeckoTerminalFetcher
from .pipeline import run_chain_pipeline, run_pipeline
from ..storage import Storage

logger = logging.getLogger(__name__)


def start_scheduler():
    """Start the scheduler and return (scheduler, bot) for further use."""
    cfg = get_config()
    log_storage_connection(logger, cfg, prefix="Scheduler")
    storage = Storage(cfg["storage_uri"])
    storage.init_db()
    storage.init_signals_db()
    bot = NotificationBot(
        cfg["telegram_bot_token"],
        storage,
        locale=cfg.get("bot_locale"),
    )
    scheduler = BackgroundScheduler()

    def exchange_job():
        asyncio.run(run_pipeline(storage, bot))

    def chain_job():
        c = get_config()
        if not c.get("gecko_terminal_enabled", True):
            logger.info(
                "Chain pipeline skipped: GeckoTerminal disabled "
                "(SIGNALX_GECKO_TERMINAL_ENABLED=0)"
            )
            return
        nets = c.get("gecko_terminal_networks") or ["eth", "bsc"]
        gecko = GeckoTerminalFetcher(networks=list(nets))
        asyncio.run(
            run_chain_pipeline(
                storage,
                bot,
                gecko_fetcher=gecko,
                apify_token=c.get("apify_token", ""),
                kol_usernames=c.get("kol_usernames") or [],
            )
        )

    def digest_job():
        c = get_config()
        asyncio.run(run_daily_digest(storage, bot, c))

    scheduler.add_job(
        exchange_job,
        "interval",
        minutes=cfg["scrape_interval_minutes"],
        id="exchange",
    )
    scheduler.add_job(
        chain_job,
        "interval",
        minutes=cfg["chain_interval_minutes"],
        id="chain",
    )

    if cfg.get("telegram_alert_mode", "instant") in ("digest", "both"):
        try:
            dtz = ZoneInfo(cfg["digest_timezone"])
        except Exception:
            dtz = ZoneInfo("UTC")
            logger.warning(
                "Invalid DIGEST_TIMEZONE=%r, using UTC for digest cron",
                cfg.get("digest_timezone"),
            )
        scheduler.add_job(
            digest_job,
            CronTrigger(
                hour=cfg["digest_hour"],
                minute=cfg["digest_minute"],
                timezone=dtz,
            ),
            id="digest",
        )
        logger.info(
            "Daily digest: %02d:%02d %s (TELEGRAM_ALERT_MODE=%s)",
            cfg["digest_hour"],
            cfg["digest_minute"],
            cfg["digest_timezone"],
            cfg.get("telegram_alert_mode"),
        )

    scheduler.start()
    return scheduler, bot
