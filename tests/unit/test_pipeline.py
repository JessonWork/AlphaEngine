"""Tests for scrape-parse-push pipeline."""
import pytest
from unittest.mock import AsyncMock, patch
from core.intelligence.ingestion.pipeline import run_pipeline
from core.intelligence.delivery.bot import NotificationBot


@pytest.mark.asyncio
async def test_pipeline_no_crash(storage):
    """Pipeline runs without crashing (mocked scraper)."""
    bot = NotificationBot("fake_token", storage)

    with patch("core.intelligence.ingestion.pipeline.BinanceScraper") as mock_scraper_cls:
        mock_scraper = mock_scraper_cls.return_value
        mock_scraper.fetch = AsyncMock(return_value=[])
        await run_pipeline(storage, bot)
