"""Tests for Bybit API fetcher (mocked)."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from core.intelligence.ingestion.scrapers.api_bybit import BybitAPIFetcher


@pytest.mark.asyncio
async def test_bybit_api_fetch_returns_list():
    """Fetch returns list of announcement items (mocked)."""
    mock_data = {
        "retCode": 0,
        "result": {
            "list": [
                {
                    "title": "New Listing: XXX (XXX) — Deposit and Trade",
                    "url": "https://announcements.bybit.com/en/article/new-listing-xxx",
                    "dateTimestamp": 1700000000000,
                }
            ]
        },
    }

    mock_resp = MagicMock()
    mock_resp.json.return_value = mock_data
    mock_resp.raise_for_status = MagicMock()

    with patch("core.intelligence.ingestion.scrapers.api_bybit.httpx.AsyncClient") as mock_client:
        mock_enter = AsyncMock()
        mock_enter.return_value.get = AsyncMock(return_value=mock_resp)
        mock_client.return_value.__aenter__ = mock_enter
        mock_client.return_value.__aexit__ = AsyncMock(return_value=None)

        fetcher = BybitAPIFetcher()
        items = await fetcher.fetch()

    assert isinstance(items, list)
    assert len(items) >= 1
    assert items[0]["title"] == "New Listing: XXX (XXX) — Deposit and Trade"
    assert "published_at" in items[0]
