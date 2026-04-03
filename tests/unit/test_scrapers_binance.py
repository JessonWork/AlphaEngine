"""Tests for Binance scraper."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.intelligence.ingestion.scrapers.binance import BinanceScraper


@pytest.mark.asyncio
async def test_binance_fetch_returns_list():
    """Fetch returns items from CMS JSON (mocked)."""
    mock_payload = {
        "success": True,
        "data": {
            "catalogs": [
                {
                    "catalogId": 48,
                    "articles": [
                        {
                            "code": "abc123def456",
                            "title": "Binance Will List XXX (XXX) for Spot Trading",
                            "releaseDate": 1700000000000,
                        },
                        {
                            "code": "fed654cba321",
                            "title": "Binance Will List YYY (YYY) for Spot Trading",
                            "releaseDate": 1700000060000,
                        },
                    ],
                }
            ],
        },
    }
    mock_resp = MagicMock()
    mock_resp.json = MagicMock(return_value=mock_payload)
    mock_resp.raise_for_status = MagicMock()

    with patch("core.intelligence.ingestion.scrapers.binance.httpx.AsyncClient") as mock_client:
        mock_enter = MagicMock()
        mock_enter.get = AsyncMock(return_value=mock_resp)
        mock_context = AsyncMock()
        mock_context.__aenter__ = AsyncMock(return_value=mock_enter)
        mock_context.__aexit__ = AsyncMock(return_value=None)
        mock_client.return_value = mock_context

        scraper = BinanceScraper()
        items = await scraper.fetch()

    assert isinstance(items, list)
    assert len(items) == 2
    for item in items:
        assert "url" in item
        assert "title" in item
        assert item["url"].startswith("https://www.binance.com/en/support/announcement/")
        assert "published_at" in item
