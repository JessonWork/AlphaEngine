"""Telegram notification bot for new listing alerts."""
from typing import Optional
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from .models import Announcement
from .storage import Storage


class NotificationBot:
    """Telegram bot for subscribing users and sending listing alerts."""

    def __init__(self, token: str, storage: Storage):
        self.token = token
        self.storage = storage
        self._init_subscribers_table()

    def _init_subscribers_table(self):
        with self.storage._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS subscribers (
                    chat_id INTEGER PRIMARY KEY,
                    plan TEXT DEFAULT 'free',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def add_subscriber(self, chat_id: int, plan: str = "free") -> bool:
        with self.storage._connect() as conn:
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO subscribers (chat_id, plan) VALUES (?, ?)",
                    (chat_id, plan),
                )
                return True
            except Exception:
                return False

    def remove_subscriber(self, chat_id: int) -> bool:
        with self.storage._connect() as conn:
            conn.execute("DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))
            return True

    def get_subscribers(self, plan: Optional[str] = None) -> list:
        with self.storage._connect() as conn:
            if plan:
                cur = conn.execute(
                    "SELECT chat_id, plan FROM subscribers WHERE plan = ?", (plan,)
                )
            else:
                cur = conn.execute("SELECT chat_id, plan FROM subscribers")
            return [{"chat_id": r[0], "plan": r[1]} for r in cur.fetchall()]

    @staticmethod
    def format_alert(ann: Announcement) -> str:
        t = ann.published_at.replace("T", " ").replace("Z", " UTC")[:19]
        return f"""[NEW LISTING ALERT]

Exchange: {ann.exchange}
Token: {ann.token}
Type: {ann.listing_type}
Time: {t}

Be early. Market moves fast."""

    async def send_alert(self, chat_id: int, ann: Announcement):
        app = Application.builder().token(self.token).build()
        await app.initialize()
        await app.bot.send_message(chat_id=chat_id, text=self.format_alert(ann))
        await app.shutdown()

    def run_polling(self):
        app = Application.builder().token(self.token).build()

        async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
            chat_id = update.effective_chat.id
            self.add_subscriber(chat_id)
            await update.message.reply_text(
                "You're subscribed! You'll receive new listing alerts."
            )

        async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
            chat_id = update.effective_chat.id
            self.remove_subscriber(chat_id)
            await update.message.reply_text("You've been unsubscribed.")

        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("stop", stop))
        app.run_polling()
