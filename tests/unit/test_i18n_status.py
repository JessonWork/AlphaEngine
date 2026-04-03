"""format_status_text：数据源行与抓取统计后缀。"""
from __future__ import annotations

from core.foundation.i18n import format_status_text


def test_format_status_shows_backoff_suffix():
    health = {
        "OKX": {
            "last_ok_at": "2026-04-01T10:00:00Z",
            "last_run_at": "2026-04-02T10:00:00Z",
            "last_error": "timeout",
            "backoff_until": "2099-01-01T00:00:00Z",
        },
    }
    text = format_status_text(
        health,
        scrape_min=2,
        chain_min=6,
        alert_mode="instant",
        gecko_networks=[],
        locale="en",
    )
    assert "backoff until" in text


def test_format_status_shows_fetch_stats():
    health = {
        "Binance": {
            "last_ok_at": "2026-04-02T10:00:00Z",
            "last_run_at": "2026-04-02T10:00:00Z",
            "last_items": 5,
            "last_new": 1,
        },
    }
    text = format_status_text(
        health,
        scrape_min=2,
        chain_min=6,
        alert_mode="instant",
        gecko_networks=["eth"],
        locale="en",
    )
    assert "Binance" in text
    assert "5" in text and "1" in text
