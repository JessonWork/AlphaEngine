"""Tests for GeckoTerminal fetcher."""
import pytest
from unittest.mock import patch
from core.intelligence.ingestion.fetchers.geckoterminal import GeckoTerminalFetcher
from core.analysis.signals import ChainSignal, score_signal


def test_parse_pool_extracts_chain_signal():
    """GeckoTerminal pool is correctly parsed to ChainSignal."""
    fetcher = GeckoTerminalFetcher()
    pool = {
        "id": "eth_0x123",
        "attributes": {
            "name": "TOKEN / WETH 0.3%",
            "pool_created_at": "2025-03-19T10:00:00Z",
            "reserve_in_usd": "50000",
            "volume_usd": {"h24": "10000"},
            "transactions": {"h24": {"buyers": 5, "sellers": 3}},
        },
        "relationships": {
            "base_token": {"data": {"id": "eth_0xabc123"}},
            "dex": {"data": {"id": "uniswap_v2"}},
        },
    }
    cs = fetcher._parse_pool(pool, "eth")
    assert cs is not None
    assert cs.token_address == "0xabc123"
    assert cs.chain == "ETH"
    assert cs.symbol == "TOKEN"
    assert cs.initial_liquidity_usd == 50000
    assert cs.volume_24h_usd == 10000
    assert cs.unique_wallets_24h == 8
    assert "uniswap" in (cs.dex or "").lower()


def test_extract_symbol_from_name():
    """Symbol extracted from pool name."""
    fetcher = GeckoTerminalFetcher()
    assert fetcher._extract_symbol_from_name("PEPE / WETH") == "PEPE"
    assert fetcher._extract_symbol_from_name("DOGE / WETH 0.05%") == "DOGE"
    assert fetcher._extract_symbol_from_name("") is None


def test_score_signal_with_chain_only():
    """Scoring works with chain signal only."""
    cs = ChainSignal(
        token_address="0x123",
        chain="ETH",
        symbol="TEST",
        initial_liquidity_usd=100_000,
        volume_24h_usd=60_000,
    )
    chain_s, x_s, ex_s, total, tier = score_signal(
        chain_signal=cs,
        on_main_exchanges=False,
        on_secondary_exchanges=False,
    )
    assert chain_s > 0
    assert total >= chain_s * 0.5
    assert tier.value in ("S", "A", "B", "C")


@pytest.mark.asyncio
async def test_fetch_new_pools_mocked():
    """GeckoTerminal fetch returns list (mocked)."""
    fetcher = GeckoTerminalFetcher(networks=["eth"])
    mock_data = {
        "data": [
            {
                "id": "eth_0xpool",
                "attributes": {
                    "name": "MOCK / WETH",
                    "pool_created_at": "2025-03-19T10:00:00Z",
                    "reserve_in_usd": "20000",
                    "volume_usd": {"h24": "5000"},
                    "transactions": {"h24": {"buyers": 2, "sellers": 1}},
                },
                "relationships": {
                    "base_token": {"data": {"id": "eth_0xmock123"}},
                    "dex": {"data": {"id": "uniswap_v2"}},
                },
            }
        ]
    }

    class MockResponse:
        def json(self):
            return mock_data

        def raise_for_status(self):
            return None

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, *args, **kwargs):
            return MockResponse()

    with patch(
        "core.intelligence.ingestion.fetchers.geckoterminal.httpx.AsyncClient",
        MockAsyncClient,
    ):
        signals = await fetcher.fetch_new_pools()
        assert isinstance(signals, list)
        if signals:
            assert isinstance(signals[0], ChainSignal)
