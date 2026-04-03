"""Tests for daily digest formatting."""
from datetime import datetime, timezone

import pytest

from core.intelligence.delivery.digest import chunk_telegram_text, run_daily_digest
from core.foundation.i18n import format_daily_digest


def test_format_daily_digest_sections():
    t0 = datetime(2026, 3, 20, 1, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 3, 20, 10, 0, tzinfo=timezone.utc)
    anns = [
        {
            "exchange": "Binance",
            "event_type": "spot_listing",
            "token": "XXX",
            "raw_title": "Will List XXX",
        }
    ]
    sigs = [
        {
            "tier": "S",
            "symbol": "AAA",
            "chain": "ETH",
            "total_score": 80.0,
            "dex_url": "https://example.com/chart",
        }
    ]
    text = format_daily_digest(
        anns,
        sigs,
        period_start=t0,
        period_end=t1,
        timezone_name="UTC",
        max_exch=10,
        max_chain=10,
        locale="zh",
    )
    assert "AlphaEngine" in text and "日报" in text
    assert "Binance" in text
    assert "XXX" in text
    assert "AAA" in text
    assert "[S]" in text


def test_format_daily_digest_en():
    t0 = datetime(2026, 3, 20, 1, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 3, 20, 10, 0, tzinfo=timezone.utc)
    text = format_daily_digest(
        [],
        [],
        period_start=t0,
        period_end=t1,
        timezone_name="UTC",
        max_exch=10,
        max_chain=10,
        locale="en",
    )
    assert "Daily Digest" in text


def test_chunk_telegram_text():
    long = "a" * 5000
    parts = chunk_telegram_text(long, limit=1000)
    assert len(parts) == 5
    assert all(len(p) <= 1000 for p in parts)


@pytest.mark.asyncio
async def test_run_daily_digest_per_subscriber_filters(storage):
    """不同订阅者收到不同日报片段（交易所 / 链上档位）。"""
    from core.intelligence.delivery.bot import NotificationBot

    storage.ensure_subscribers_table()
    storage.subscriber_add_if_missing(111, "free")
    storage.subscriber_merge_settings(111, {"exchanges": ["Binance"], "chain_tiers": ["S"]})
    storage.subscriber_add_if_missing(222, "free")
    storage.subscriber_merge_settings(222, {"exchanges": ["OKX"], "chain_tiers": ["B"]})

    sent = {"n": 0, "texts": []}

    async def capture_plain(chat_id, text):
        sent["n"] += 1
        sent["texts"].append((chat_id, text))

    bot = NotificationBot("fake", storage)
    bot.get_subscribers = lambda plan=None: storage.list_subscribers(plan)
    bot.send_plain_text = capture_plain

    storage.set_bot_meta("last_digest_at", "2020-01-01 00:00:00")

    with storage._connect() as conn:
        storage._ex(
            conn,
            """
            INSERT INTO exchange_announcements
            (exchange, event_type, url, published_at, raw_title, token, created_at)
            VALUES ('Binance', 'spot_listing', 'https://b', '2026-03-20T01:00:00Z', 't', 'AA',
                    '2026-03-20 10:00:00')
            """,
        )
        storage._ex(
            conn,
            """
            INSERT INTO exchange_announcements
            (exchange, event_type, url, published_at, raw_title, token, created_at)
            VALUES ('OKX', 'spot_listing', 'https://o', '2026-03-20T01:00:00Z', 't', 'BB',
                    '2026-03-20 10:00:00')
            """,
        )
        storage._ex(
            conn,
            """
            INSERT INTO scored_signals
            (token_address, chain, symbol, chain_score, x_score, exchange_score,
             total_score, tier, on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
             chain_signal_json, x_signal_json, created_at)
            VALUES ('0x1','ETH','S1',1,1,1,80,'S',0,0,'u','2026-03-20T02:00:00Z',NULL,NULL,
                    '2026-03-20 10:00:00')
            """,
        )
        storage._ex(
            conn,
            """
            INSERT INTO scored_signals
            (token_address, chain, symbol, chain_score, x_score, exchange_score,
             total_score, tier, on_main_exchanges, on_secondary_exchanges, dex_url, scored_at,
             chain_signal_json, x_signal_json, created_at)
            VALUES ('0x2','ETH','B1',1,1,1,40,'B',0,0,'u','2026-03-20T02:00:00Z',NULL,NULL,
                    '2026-03-20 10:00:00')
            """,
        )

    cfg = {
        "digest_timezone": "UTC",
        "digest_idempotency": False,
        "digest_chain_tiers": ["S", "A"],
        "digest_max_exchange": 40,
        "digest_max_chain": 25,
        "bot_locale": "en",
    }
    await run_daily_digest(storage, bot, cfg)

    assert sent["n"] == 2
    by_chat = dict(sent["texts"])
    assert "Binance" in by_chat[111] and "OKX" not in by_chat[111]
    assert "OKX" in by_chat[222] and "Binance" not in by_chat[222]
    assert "[S]" in by_chat[111] and "[B]" not in by_chat[111]
    assert "[B]" in by_chat[222] and "[S]" not in by_chat[222]
