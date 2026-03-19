import sqlite3
from pathlib import Path
from .models import Announcement


class Storage:
    def __init__(self, db_path: str):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS announcements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    exchange TEXT NOT NULL,
                    token TEXT NOT NULL,
                    listing_type TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    published_at TEXT NOT NULL,
                    raw_title TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """
            )

    def save_announcement(self, ann: Announcement) -> bool:
        with self._connect() as conn:
            try:
                conn.execute(
                    "INSERT INTO announcements (exchange, token, listing_type, url, published_at, raw_title) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        ann.exchange,
                        ann.token,
                        ann.listing_type,
                        ann.url,
                        ann.published_at,
                        ann.raw_title,
                    ),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def get_recent(self, count: int = 100):
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                "SELECT * FROM announcements ORDER BY created_at DESC LIMIT ?",
                (count,),
            )
            return [dict(r) for r in cur.fetchall()]
