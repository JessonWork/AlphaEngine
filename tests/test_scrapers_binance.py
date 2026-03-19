"""Tests for Binance scraper."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from signalx.scrapers.binance import BinanceScraper


@pytest.mark.asyncio
async def test_binance_fetch_returns_list():
    """Fetch returns list of announcement items (mocked to avoid network)."""
    mock_html = """
    <html>
    <body>
    <a href="/en/support/announcement/binance-will-list-xxx-123">Binance Will List XXX (XXX)</a>
    <a href="/en/support/announcement/binance-will-list-yyy-456">Binance Will List YYY (YYY)</a>
    </body>
    </html>
    """
    mock_resp = MagicMock()
    mock_resp.text = mock_html
    mock_resp.raise_for_status = MagicMock()

    with patch("signalx.scrapers.binance.httpx.AsyncClient") as mock_client:
        mock_enter = MagicMock()
        mock_enter.get = AsyncMock(return_value=mock_resp)
        mock_context = AsyncMock()
        mock_context.__aenter__ = AsyncMock(return_value=mock_enter)
        mock_context.__aexit__ = AsyncMock(return_value=None)
        mock_client.return_value = mock_context

        scraper = BinanceScraper()
        items = await scraper.fetch()

    assert isinstance(items, list)
    assert len(items) >= 1
    for item in items:
        assert "url" in item
        assert "title" in item
