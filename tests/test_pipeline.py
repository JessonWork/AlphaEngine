"""Tests for scrape-parse-push pipeline."""
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from signalx.storage import Storage
from signalx.pipeline import run_pipeline
from signalx.bot import NotificationBot


@pytest.mark.asyncio
async def test_pipeline_no_crash():
    """Pipeline runs without crashing (mocked scraper)."""
    db = Path("/tmp/signalx_pipeline_test.db")
    if db.exists():
        db.unlink()
    storage = Storage(str(db))
    storage.init_db()
    bot = NotificationBot("fake_token", storage)

    with patch("signalx.pipeline.BinanceScraper") as mock_scraper_cls:
        mock_scraper = mock_scraper_cls.return_value
        mock_scraper.fetch = AsyncMock(return_value=[])
        await run_pipeline(storage, bot)
