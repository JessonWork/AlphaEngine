"""Tests for Bitget scraper."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from core.intelligence.ingestion.scrapers.bitget import BitgetScraper


@pytest.mark.asyncio
async def test_bitget_fetch_returns_list():
    """Fetch returns list of announcement items (mocked)."""
    mock_html = """
    <html><body>
    <a href="/support/articles/123">Bitget Will List XXX (XXX) in the Innovation Zone</a>
    </body></html>
    """
    mock_resp = MagicMock()
    mock_resp.text = mock_html
    mock_resp.raise_for_status = MagicMock()

    with patch("core.intelligence.ingestion.scrapers.bitget.httpx.AsyncClient") as mock_client:
        mock_context = AsyncMock()
        mock_context.__aenter__.return_value.get = AsyncMock(return_value=mock_resp)
        mock_context.__aexit__.return_value = None
        mock_client.return_value = mock_context

        scraper = BitgetScraper()
        items = await scraper.fetch()

    assert isinstance(items, list)
    assert len(items) >= 1
    assert "url" in items[0] and "title" in items[0]
