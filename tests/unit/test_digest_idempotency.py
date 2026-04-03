"""日报 D-01：同日成功后可跳过。"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from core.intelligence.delivery import digest as digest_mod
from core.intelligence.delivery.digest import run_daily_digest


@pytest.mark.asyncio
async def test_daily_digest_skips_when_ingest_succeeded(storage, monkeypatch):
    st = storage
    st.ingest_mark_success("digest_telegram", "UTC:2030-11-07")

    class _ShimDatetime:
        @staticmethod
        def now(tz=None):
            from datetime import datetime as _dt

            if tz is not None:
                return _dt(2030, 11, 7, 15, 0, 0, tzinfo=tz)
            return _dt(2030, 11, 7, 7, 0, 0, tzinfo=digest_mod.timezone.utc)

    monkeypatch.setattr(digest_mod, "datetime", _ShimDatetime)

    sent = {"n": 0}

    async def no_send(*_a, **_k):
        sent["n"] += 1

    bot = MagicMock()
    bot.get_subscribers.return_value = [{"chat_id": 1, "settings": {}}]
    bot.send_plain_text = no_send
    monkeypatch.setattr(digest_mod, "build_digest_briefing", AsyncMock(return_value=None))

    await run_daily_digest(
        st,
        bot,
        {
            "digest_timezone": "UTC",
            "digest_idempotency": True,
            "digest_chain_tiers": ["S"],
            "digest_max_exchange": 40,
            "digest_max_chain": 25,
            "bot_locale": "zh",
        },
    )
    assert sent["n"] == 0
