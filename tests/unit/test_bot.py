"""Tests for Telegram notification bot."""
from core.foundation.i18n import format_exchange_alert
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement


def test_format_announcement_message_zh():
    """ZH alert contains exchange, token, and time."""
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://a.com",
        published_at="2025-01-01T10:00:00Z",
        raw_title="Binance Will List XXX",
        token="XXX",
    )
    msg = format_exchange_alert(ann, "zh")
    assert "Binance" in msg
    assert "XXX" in msg
    assert "10:00" in msg
    assert "新现货" in msg or "[" in msg


def test_format_announcement_message_en():
    """EN alert uses English labels."""
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://a.com",
        published_at="2025-01-01T10:00:00Z",
        raw_title="Binance Will List XXX",
        token="XXX",
    )
    msg = format_exchange_alert(ann, "en")
    assert "Binance" in msg
    assert "NEW SPOT LISTING" in msg
