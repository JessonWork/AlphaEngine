"""Configuration from environment variables."""
import os


def get_config():
    """Load config from environment."""
    return {
        "telegram_bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        "db_path": os.environ.get("DB_PATH", "./data/signalx.db"),
        "scrape_interval_minutes": int(os.environ.get("SCRAPE_INTERVAL_MINUTES", "2")),
    }
