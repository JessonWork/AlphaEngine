"""CLI entrypoint for SignalX."""
import sys


def main():
    """Run scheduler + Telegram bot."""
    from .config import get_config
    from .scheduler import start_scheduler

    cfg = get_config()
    if not cfg["telegram_bot_token"]:
        print("Set TELEGRAM_BOT_TOKEN in .env")
        sys.exit(1)

    scheduler, bot = start_scheduler()
    print("Scheduler started. Running bot...")
    bot.run_polling()
