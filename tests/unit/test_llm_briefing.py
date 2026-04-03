"""LLM briefing helpers (no network by default)."""
from unittest.mock import AsyncMock, patch

import pytest

from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from harness.runtime.agent.llm_briefing import (
    build_exchange_briefing,
    llm_briefing_enabled,
    _briefing_urls_safe,
)


def test_llm_disabled_without_style():
    assert not llm_briefing_enabled({"telegram_push_style": "template"})


def test_llm_enabled_requires_key():
    assert not llm_briefing_enabled({"telegram_push_style": "llm", "openai_api_key": ""})
    assert llm_briefing_enabled(
        {"telegram_push_style": "llm", "openai_api_key": "sk-test"}
    )


@pytest.mark.asyncio
async def test_build_exchange_without_key_returns_none():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://a.example/ann",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
        token="X",
    )
    cfg = {"telegram_push_style": "llm", "openai_api_key": ""}
    assert await build_exchange_briefing(ann, priority_tier="S", locale="zh", cfg=cfg) is None


@pytest.mark.asyncio
async def test_build_exchange_rejects_output_missing_url():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://a.example/ann",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
    )
    cfg = {
        "telegram_push_style": "llm",
        "openai_api_key": "sk-x",
        "openai_base_url": "https://api.openai.com/v1",
        "openai_model": "gpt-4o-mini",
        "llm_timeout_seconds": 30.0,
    }
    with patch(
        "harness.runtime.agent.llm_briefing._chat_completion",
        new_callable=AsyncMock,
        return_value="简报无链接胡说",
    ):
        out = await build_exchange_briefing(
            ann, priority_tier="S", locale="zh", cfg=cfg
        )
    assert out is None


@pytest.mark.asyncio
async def test_build_exchange_accepts_output_with_url():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://a.example/ann",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
    )
    cfg = {
        "telegram_push_style": "llm",
        "openai_api_key": "sk-x",
        "openai_base_url": "https://api.openai.com/v1",
        "openai_model": "gpt-4o-mini",
        "llm_timeout_seconds": 30.0,
    }
    good = "📌\n分析\n来源 https://a.example/ann"
    with patch(
        "harness.runtime.agent.llm_briefing._chat_completion",
        new_callable=AsyncMock,
        return_value=good,
    ):
        out = await build_exchange_briefing(
            ann, priority_tier="S", locale="zh", cfg=cfg
        )
    assert good in out and "DYOR" in out


def test_briefing_urls_safe():
    assert _briefing_urls_safe("x https://a.com", ["https://a.com"])
    assert not _briefing_urls_safe("no url", ["https://a.com"])
