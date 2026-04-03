"""Fusion: EXCHANGE_LISTING + scored chain snapshot (same symbol, window)."""
import json

from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.analysis.signals.engine import EngineConfig, persist_exchange_engine_signal
from core.analysis.signals.fusion import (
    compute_fused_score,
    fusion_signal_key,
    try_fusion_after_chain,
    try_fusion_after_exchange,
)
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier
from core.intelligence.storage import Storage


def test_fusion_signal_key_stable():
    a = fusion_signal_key(1, 2)
    b = fusion_signal_key(1, 2)
    c = fusion_signal_key(1, 3)
    assert a == b
    assert a != c


def test_compute_fused_score_caps():
    assert compute_fused_score(90.0, "S") == 100.0
    assert compute_fused_score(50.0, "B") == 54.0


def test_fusion_after_listing_when_chain_exists(tmp_path, postgres_dsn):
    db = tmp_path / "fus1.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    cs = ChainSignal(token_address="0xp", chain="ETH", symbol="FUSX")
    ch = ScoredSignal(
        token_address="0xp",
        chain="ETH",
        symbol="FUSX",
        chain_signal=cs,
        tier=SignalTier.B,
        total_score=40.0,
        chain_score=30.0,
        x_score=5.0,
        exchange_score=5.0,
        dex_url="https://g",
        scored_at="2026-03-20T12:00:00Z",
    )
    st.save_scored_signal(ch)
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://binance.com/l",
        published_at="2026-03-20T12:30:00Z",
        raw_title="list FUSX",
        token="FUSX",
    )
    eng = persist_exchange_engine_signal(st, ann, 9, 10, "S")
    assert eng is not None
    fu = try_fusion_after_exchange(st, engine_block=eng, ann=ann)
    assert fu is not None
    assert fu["kind"] == "FUSED_LISTING_ONCHAIN"
    assert fu.get("public_signal_id")
    rows = st.api_list_engine_signals(after_id=0, limit=20)
    kinds = {r["kind"] for r in rows}
    assert "FUSED_LISTING_ONCHAIN" in kinds
    fused = [r for r in rows if r["kind"] == "FUSED_LISTING_ONCHAIN"][0]
    ev = json.loads(fused["evidence_json"])
    assert len(ev) == 2


def test_fusion_after_chain_when_listing_engine_exists(tmp_path, postgres_dsn):
    db = tmp_path / "fus2.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://okx.com/l2",
        published_at="2026-03-20T14:00:00Z",
        raw_title="list ABC",
        token="ABC",
    )
    eng = persist_exchange_engine_signal(st, ann, 1, 2, "A")
    assert eng is not None
    cs = ChainSignal(token_address="0xa", chain="BSC", symbol="ABC")
    sig = ScoredSignal(
        token_address="0xa",
        chain="BSC",
        symbol="ABC",
        chain_signal=cs,
        tier=SignalTier.B,
        total_score=38.0,
        chain_score=28.0,
        x_score=5.0,
        exchange_score=5.0,
        dex_url="https://g2",
        scored_at="2026-03-20T14:10:00Z",
    )
    sid = st.save_scored_signal(sig)
    fu = try_fusion_after_chain(
        st, scored_signal_id=sid, symbol="ABC", chain_tier="B"
    )
    assert fu is not None
    assert fu["fusion"] is True


def test_fusion_duplicate_pair_returns_none(tmp_path, postgres_dsn):
    db = tmp_path / "fus3.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    cs = ChainSignal(token_address="0xz", chain="ETH", symbol="DUP")
    ch = ScoredSignal(
        token_address="0xz",
        chain="ETH",
        symbol="DUP",
        chain_signal=cs,
        tier=SignalTier.A,
        total_score=55.0,
        chain_score=40.0,
        x_score=10.0,
        exchange_score=5.0,
        dex_url="https://g",
        scored_at="2026-03-20T15:00:00Z",
    )
    st.save_scored_signal(ch)
    ann = ExchangeAnnouncement(
        exchange="Bybit",
        event_type=EventType.SPOT_LISTING,
        url="https://bybit.com/d",
        published_at="2026-03-20T15:05:00Z",
        raw_title="x",
        token="DUP",
    )
    eng = persist_exchange_engine_signal(st, ann, 3, 4, "S")
    fu1 = try_fusion_after_exchange(st, engine_block=eng, ann=ann)
    fu2 = try_fusion_after_exchange(st, engine_block=eng, ann=ann)
    assert fu1 is not None
    assert fu2 is None


def test_fusion_respects_disabled(tmp_path, postgres_dsn):
    db = tmp_path / "fus4.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    cs = ChainSignal(token_address="0xq", chain="ETH", symbol="OFF")
    ch = ScoredSignal(
        token_address="0xq",
        chain="ETH",
        symbol="OFF",
        chain_signal=cs,
        tier=SignalTier.S,
        total_score=80.0,
        chain_score=50.0,
        x_score=20.0,
        exchange_score=10.0,
        dex_url="https://g",
        scored_at="2026-03-20T16:00:00Z",
    )
    st.save_scored_signal(ch)
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://b.com/o",
        published_at="2026-03-20T16:01:00Z",
        raw_title="x",
        token="OFF",
    )
    eng = persist_exchange_engine_signal(st, ann, 5, 6, "S")
    cfg = EngineConfig.defaults()
    cfg.fusion_enabled = False
    assert try_fusion_after_exchange(st, engine_block=eng, ann=ann, ec=cfg) is None
