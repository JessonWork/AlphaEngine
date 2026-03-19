import pytest
from pathlib import Path
from signalx.storage import Storage
from signalx.models import Announcement


def test_storage_creates_db_and_table():
    db_path = Path("/tmp/signalx_test.db")
    if db_path.exists():
        db_path.unlink()
    storage = Storage(str(db_path))
    storage.init_db()
    assert db_path.exists()


def test_storage_save_and_get_announcement():
    db_path = Path("/tmp/signalx_test2.db")
    if db_path.exists():
        db_path.unlink()
    storage = Storage(str(db_path))
    storage.init_db()
    ann = Announcement(
        exchange="Binance",
        token="XXX",
        listing_type="Spot",
        url="https://a.com",
        published_at="2025-01-01T10:00:00Z",
    )
    storage.save_announcement(ann)
    rows = storage.get_recent(count=1)
    assert len(rows) == 1
    assert rows[0]["exchange"] == "Binance"
    assert rows[0]["token"] == "XXX"
