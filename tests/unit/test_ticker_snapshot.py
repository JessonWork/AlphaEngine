from core.intelligence.ingestion.fetchers.ticker_snapshot import (
    RawTickerSnapshot,
    fetch_okx_ticker_sync,
    okx_inst_id_from_chain_symbol,
    okx_inst_id_heuristic,
)
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement


def test_okx_inst_id_from_chain_symbol():
    assert okx_inst_id_from_chain_symbol(" pepe ") == "PEPE-USDT"
    assert okx_inst_id_from_chain_symbol("") is None


def test_okx_inst_id_heuristic_spot():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://x",
        published_at="2026-01-01T00:00:00Z",
        raw_title="t",
        token="PEPE",
    )
    assert okx_inst_id_heuristic(ann) == "PEPE-USDT"


def test_okx_inst_id_heuristic_futures():
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.FUTURES_LISTING,
        url="https://x",
        published_at="2026-01-01T00:00:00Z",
        raw_title="t",
        token="BTC",
    )
    assert okx_inst_id_heuristic(ann) == "BTC-USDT-SWAP"


def test_fetch_okx_ticker_sync_mock(monkeypatch):
    class Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "code": "0",
                "data": [{"instId": "AAA-USDT", "last": "0.42", "ts": "99"}],
            }

    class Client:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, params=None):
            assert "ticker" in url
            assert params.get("instId") == "AAA-USDT"
            return Resp()

    monkeypatch.setattr(
        "core.intelligence.ingestion.fetchers.ticker_snapshot.httpx.Client",
        Client,
    )
    got = fetch_okx_ticker_sync(inst_id="AAA-USDT", base_url="https://www.okx.com")
    assert isinstance(got, RawTickerSnapshot)
    assert got.last == "0.42"
    assert got.inst_id == "AAA-USDT"
