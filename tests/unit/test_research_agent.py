"""投研 Agent：配置、抓取边界、带 mock 的单轮对话。"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from harness.runtime.agent.research_agent import (
    fetch_document_url,
    research_agent_available,
    run_research_agent,
    run_research_tool,
)
from core.intelligence.storage import Storage


def test_research_agent_available_requires_key(monkeypatch):
    monkeypatch.setenv("SIGNALX_RESEARCH_AGENT_ENABLED", "1")
    from core.foundation.config import get_config

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = {**get_config(), "openai_api_key": ""}
    assert research_agent_available(cfg) is False
    cfg2 = {**cfg, "openai_api_key": "sk-x"}
    assert research_agent_available(cfg2) is True


def test_research_agent_disabled_flag(monkeypatch, postgres_dsn):
    from core.foundation.config import get_config

    monkeypatch.setenv("SIGNALX_RESEARCH_AGENT_ENABLED", "0")
    cfg = get_config()
    assert cfg["research_agent_enabled"] is False
    assert research_agent_available(cfg) is False


@pytest.mark.asyncio
async def test_fetch_document_url_requires_https():
    cfg = {"research_url_allowlist": ["binance.com"], "research_fetch_max_bytes": 1000, "research_fetch_timeout_seconds": 5}
    out = await fetch_document_url("http://www.binance.com/foo", cfg)
    assert "only_https" in out


@pytest.mark.asyncio
async def test_fetch_document_url_host_blocked():
    cfg = {"research_url_allowlist": ["binance.com"], "research_fetch_max_bytes": 1000, "research_fetch_timeout_seconds": 5}
    out = await fetch_document_url("https://evil.example/phish", cfg)
    data = __import__("json").loads(out)
    assert data.get("ok") is False


@pytest.mark.asyncio
async def test_run_research_tool_announcement_not_found(postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_db()
    out = await run_research_tool(st, "get_exchange_announcement_by_id", {"announcement_id": 999}, {})
    assert "not_found" in out


@pytest.mark.asyncio
async def test_run_research_tool_announcement_hit(postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_db()
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://binance.com/x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="Test",
        token="ABC",
    )
    aid = st.save_announcement(ann)
    assert aid is not None
    out = await run_research_tool(
        st, "get_exchange_announcement_by_id", {"announcement_id": aid}, {}
    )
    assert "Binance" in out
    assert "ABC" in out


@pytest.mark.asyncio
async def test_run_research_agent_no_tool_call(postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_db()
    cfg = {
        "openai_api_key": "sk-test",
        "openai_base_url": "https://api.openai.com/v1",
        "openai_model": "gpt-4o-mini",
        "research_openai_model": "gpt-4o-mini",
        "research_agent_enabled": True,
        "research_max_tool_rounds": 4,
        "research_max_output_tokens": 400,
        "llm_timeout_seconds": 30.0,
        "research_url_allowlist": ["binance.com"],
    }

    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {"message": {"content": "Here is a neutral summary.", "tool_calls": None}}
                ]
            }

    mock_cm = MagicMock()
    mock_cm.post = AsyncMock(return_value=_Resp())
    mock_cm.__aenter__ = AsyncMock(return_value=mock_cm)
    mock_cm.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "harness.runtime.agent.openai_tool_loop.httpx.AsyncClient", return_value=mock_cm
    ):
        out, tr = await run_research_agent(
            st, "What is AlphaEngine?", locale="en", cfg=cfg
        )
    assert out
    assert "neutral summary" in out
    assert "investment advice" in out.lower() or "DYOR" in out
    assert len(tr) == 2
    assert tr[0]["role"] == "user"
    assert tr[1]["role"] == "assistant"
