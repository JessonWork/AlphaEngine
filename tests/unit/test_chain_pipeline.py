"""Tests for chain signal pipeline."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from core.intelligence.delivery.bot import NotificationBot
from core.intelligence.ingestion.pipeline import run_chain_pipeline
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier


@pytest.fixture(autouse=True)
def _force_instant_alert_mode(monkeypatch):
    """本测试依赖即时推送与 24h 去重；避免受宿主机 TELEGRAM_ALERT_MODE 影响。"""
    monkeypatch.setenv("TELEGRAM_ALERT_MODE", "instant")


@pytest.fixture
def temp_db(storage):
    return storage


@pytest.fixture
def mock_bot(temp_db):
    return NotificationBot("fake_token", temp_db)


@pytest.mark.asyncio
async def test_chain_pipeline_no_crash(temp_db, mock_bot):
    """Chain pipeline runs without crashing (mocked GeckoTerminal)."""
    mock_signals = [
        ChainSignal(
            token_address="0xabc",
            chain="ETH",
            symbol="TEST",
            initial_liquidity_usd=10_000,
        )
    ]

    with patch(
        "core.intelligence.ingestion.pipeline.GeckoTerminalFetcher"
    ) as mock_gt_cls:
        mock_fetcher = MagicMock()
        mock_fetcher.fetch_new_pools = AsyncMock(return_value=mock_signals)
        mock_gt_cls.return_value = mock_fetcher

        await run_chain_pipeline(temp_db, mock_bot)

    # Should have saved signal
    with temp_db._connect() as conn:
        cur = temp_db._ex(
            conn,
            "SELECT COUNT(*) AS n FROM scored_signals WHERE token_address = '0xabc'",
        )
        assert cur.fetchone()[0] >= 1


@pytest.mark.asyncio
async def test_chain_pipeline_deduplication(temp_db, mock_bot):
    """Same S-tier signal not pushed twice within 24h."""
    mock_signals = [
        ChainSignal(
            token_address="0xdedup",
            chain="ETH",
            symbol="DUP",
            initial_liquidity_usd=200_000,
            volume_24h_usd=100_000,
        )
    ]

    push_count = 0

    async def count_send(chat_id, sig):
        nonlocal push_count
        push_count += 1

    mock_bot.send_signal_alert = AsyncMock(side_effect=count_send)
    with patch(
            "core.intelligence.ingestion.pipeline.GeckoTerminalFetcher"
        ) as mock_gt_cls:
            mock_fetcher = MagicMock()
            mock_fetcher.fetch_new_pools = AsyncMock(return_value=mock_signals)
            mock_gt_cls.return_value = mock_fetcher

            mock_bot.add_subscriber(12345)

            await run_chain_pipeline(temp_db, mock_bot)
            first_run = push_count

            await run_chain_pipeline(temp_db, mock_bot)
            second_run = push_count - first_run

    # Second run should not push again (dedup)
    assert second_run == 0
