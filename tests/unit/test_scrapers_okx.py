"""Tests for OKX scraper."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from core.intelligence.ingestion.scrapers.okx import OKXScraper


@pytest.mark.asyncio
async def test_okx_fetch_returns_list():
    """Fetch returns list of announcement items (mocked)."""
    mock_html = """
    <html><body>
    <a href="/en-us/help/okx-to-list-sent-sentient-for-spot-trading">OKX to list SENT (Sentient) for spot trading</a>
    </body></html>
    """
    mock_resp = MagicMock()
    mock_resp.text = mock_html
    mock_resp.raise_for_status = MagicMock()

    with patch("core.intelligence.ingestion.scrapers.okx.httpx.AsyncClient") as mock_client:
        mock_context = AsyncMock()
        mock_enter = MagicMock()
        mock_enter.get = AsyncMock(return_value=mock_resp)
        mock_context.__aenter__ = AsyncMock(return_value=mock_enter)
        mock_context.__aexit__ = AsyncMock(return_value=None)
        mock_client.return_value = mock_context

        scraper = OKXScraper()
        items = await scraper.fetch()

    assert isinstance(items, list)
    for item in items:
        assert "url" in item
        assert "title" in item
