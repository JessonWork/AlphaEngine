"""Tests for Telegram notification bot."""
import pytest
from signalx.bot import NotificationBot
from signalx.models import Announcement


def test_format_announcement_message():
    """Alert message contains exchange, token, type, and time."""
    ann = Announcement(
        exchange="Binance",
        token="XXX",
        listing_type="Spot",
        url="https://a.com",
        published_at="2025-01-01T10:00:00Z",
    )
    msg = NotificationBot.format_alert(ann)
    assert "Binance" in msg
    assert "XXX" in msg
    assert "Spot" in msg
    assert "10:00" in msg
