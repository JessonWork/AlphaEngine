"""Tests for Gate.io scraper."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from core.intelligence.ingestion.scrapers.gateio import GateIOScraper


@pytest.mark.asyncio
async def test_gateio_fetch_returns_list():
    """Fetch returns list of announcement items (mocked)."""
    mock_html = """
    <html><body>
    <a href="/announcements/article/123">Gate.io Will List XXX (XXX) for Spot Trading</a>
    </body></html>
    """
    mock_resp = MagicMock()
    mock_resp.text = mock_html
    mock_resp.raise_for_status = MagicMock()

    with patch("core.intelligence.ingestion.scrapers.gateio.httpx.AsyncClient") as mock_client:
        mock_enter = MagicMock()
        mock_enter.get = AsyncMock(return_value=mock_resp)
        mock_context = AsyncMock()
        mock_context.__aenter__ = AsyncMock(return_value=mock_enter)
        mock_context.__aexit__ = AsyncMock(return_value=None)
        mock_client.return_value = mock_context

        scraper = GateIOScraper()
        items = await scraper.fetch()

    assert isinstance(items, list)
    assert len(items) >= 1
    assert "url" in items[0] and "title" in items[0]
