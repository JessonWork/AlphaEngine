import json

import pytest

from core.analysis.features.registry import BUILTIN_FEATURE_DEFINITIONS
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier, XSignal
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement


def test_storage_init_and_announcements_roundtrip(storage):
    storage.init_db()
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://a.com",
        published_at="2025-01-01T10:00:00Z",
        raw_title="Binance Will List XXX",
        token="XXX",
    )
    row_id = storage.save_announcement(ann)
    assert row_id is not None and row_id >= 1
    sig_id = storage.record_exchange_signal(row_id, "S", ann)
    assert sig_id >= 1
    sig_rows = storage.api_list_exchange_signals(after_id=0, limit=10)
    assert len(sig_rows) == 1
    assert sig_rows[0]["announcement_id"] == row_id
    rows = storage.get_recent(count=1)
    assert len(rows) == 1
    assert rows[0]["exchange"] == "Binance"
    assert rows[0]["token"] == "XXX"


def test_pushed_signal_dedup_uses_utc_parsing(storage):
    storage.init_signals_db()
    storage.mark_signal_pushed("0xabc", "ETH", "A")
    assert storage.was_signal_pushed_recently("0xabc", "ETH", "A", hours=24)
    with storage._connect() as conn:
        storage._ex(
            conn,
            """
            INSERT INTO pushed_signals (token_address, chain, tier, pushed_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (token_address, chain) DO UPDATE SET
                tier = EXCLUDED.tier,
                pushed_at = EXCLUDED.pushed_at
            """,
            ("0xlegacy", "ETH", "S", "2026-01-15T10:00:00Z"),
        )
    assert storage.was_signal_pushed_recently("0xlegacy", "ETH", "S", hours=24) is False


def test_chain_signals_emission(storage):
    storage.init_signals_db()
    cs = ChainSignal(token_address="0xabc", chain="ETH", symbol="AA")
    sig = ScoredSignal(
        token_address="0xabc",
        chain="ETH",
        symbol="AA",
        chain_signal=cs,
        tier=SignalTier.A,
        total_score=55.0,
        chain_score=40.0,
        x_score=10.0,
        exchange_score=5.0,
        dex_url="https://gt/x",
        scored_at="2026-01-01T00:00:00Z",
    )
    rid = storage.save_scored_signal(sig)
    assert rid is not None
    cid = storage.record_chain_signal_emission(rid, sig, emit_reason="telegram")
    assert cid >= 1
    rows = storage.api_list_chain_signals(after_id=0, limit=10)
    assert len(rows) == 1
    assert rows[0]["scored_signal_id"] == rid
    assert rows[0]["emit_reason"] == "telegram"
    assert rows[0].get("public_signal_id")
    assert len(str(rows[0]["public_signal_id"])) >= 16
    by_pub = storage.api_get_chain_signal_by_public_id(rows[0]["public_signal_id"])
    assert by_pub and by_pub["id"] == cid
    assert by_pub.get("intelligence_assessment_id") is None


def test_chain_signal_emission_inherits_intelligence_assessment_id(storage):
    from core.intelligence.assessment import (
        IntelligenceAssessment,
        SourceAgreement,
        scored_signal_fact_ref,
    )

    storage.init_signals_db()
    cs = ChainSignal(token_address="0xi2c", chain="ETH", symbol="CC")
    sig = ScoredSignal(
        token_address="0xi2c",
        chain="ETH",
        symbol="CC",
        chain_signal=cs,
        tier=SignalTier.A,
        total_score=60.0,
        chain_score=60.0,
        x_score=0.0,
        exchange_score=0.0,
        dex_url="https://gt/c",
        scored_at="2026-01-01T00:00:00Z",
    )
    rid = storage.save_scored_signal(sig)
    assert rid is not None
    aid = storage.save_intelligence_assessment(
        IntelligenceAssessment(
            subject_type="chain_pool",
            subject_key="ETH:0xi2c",
            assessment_kind="chain_pool_v1",
            source_agreement=SourceAgreement.SINGLE_SOURCE,
            confidence=0.55,
            fact_refs=(scored_signal_fact_ref(int(rid)),),
        )
    ).assessment_id
    storage.update_scored_signal_intelligence_assessment_id(int(rid), int(aid))
    cid = storage.record_chain_signal_emission(rid, sig, emit_reason="telegram")
    row = storage.api_get_chain_signal_by_id(cid)
    assert row is not None
    assert int(row["intelligence_assessment_id"]) == int(aid)


def test_save_scored_signal_upsert_preserves_id_and_ulid(storage):
    storage.init_signals_db()
    sig1 = ScoredSignal(
        token_address="0xup",
        chain="ETH",
        symbol="U",
        chain_signal=ChainSignal(
            token_address="0xup", chain="ETH", symbol="U"
        ),
        tier=SignalTier.B,
        total_score=40.0,
        chain_score=40.0,
        x_score=0.0,
        exchange_score=0.0,
        dex_url="https://d",
        scored_at="2026-01-01T00:00:00Z",
    )
    rid1 = storage.save_scored_signal(sig1)
    assert rid1 is not None
    row1 = storage.api_get_scored_signal_by_id(rid1)
    ulid1 = row1.get("public_signal_id") if row1 else None
    assert ulid1

    sig2 = ScoredSignal(
        token_address="0xup",
        chain="ETH",
        symbol="U",
        chain_signal=ChainSignal(
            token_address="0xup", chain="ETH", symbol="U"
        ),
        tier=SignalTier.A,
        total_score=88.0,
        chain_score=88.0,
        x_score=0.0,
        exchange_score=0.0,
        dex_url="https://d",
        scored_at="2026-01-02T00:00:00Z",
    )
    rid2 = storage.save_scored_signal(sig2)
    assert rid2 == rid1
    row2 = storage.api_get_scored_signal_by_id(rid2)
    assert row2.get("public_signal_id") == ulid1
    assert float(row2["total_score"]) == 88.0


def test_save_scored_signal_serializes_aux_json(storage):
    storage.init_signals_db()
    cs = ChainSignal(
        token_address="0x1",
        chain="ETH",
        symbol="Z",
        dex="uni",
        volume_24h_usd=1234.5,
    )
    sig = ScoredSignal(
        token_address="0x1",
        chain="ETH",
        symbol="Z",
        chain_signal=cs,
        x_signal=XSignal(token_symbol="Z", kol_mention_count=3),
        tier=SignalTier.S,
        total_score=90.0,
        chain_score=50.0,
        x_score=30.0,
        exchange_score=10.0,
        dex_url="https://d",
        scored_at="2026-01-01T00:00:00Z",
    )
    rid = storage.save_scored_signal(sig)
    assert rid is not None
    rows = storage.api_list_scored_signals(after_id=0, limit=5)
    assert rows[0].get("public_signal_id")
    assert len(str(rows[0]["public_signal_id"])) == 26
    assert "chain" in (rows[0].get("chain_signal_json") or "")
    assert "kol_mention_count" in (rows[0].get("x_signal_json") or "")
    prov = json.loads(rows[0].get("provenance_json") or "{}")
    assert prov.get("pipeline_segment") == "chain_scored_signal_v1"
    assert prov.get("feature_manifest_matches_builtin") is False
    assert prov.get("feature_manifest_applied_count") == 0
    assert "feature_manifest_applied_hash" in prov
    assert "feature_manifest_builtin_hash" in prov


def test_save_scored_signal_provenance_merges_market_extra(storage):
    storage.init_signals_db()
    sig = ScoredSignal(
        token_address="0x9",
        chain="ETH",
        symbol="ZZ",
        tier=SignalTier.B,
        total_score=40.0,
        chain_score=10.0,
        x_score=10.0,
        exchange_score=10.0,
        dex_url="https://d",
        scored_at="2026-01-01T00:00:00Z",
        market_feature_extra={"raw_exchange_ticker": {"inst_id": "ZZ-USDT"}},
        feature_applied=BUILTIN_FEATURE_DEFINITIONS,
    )
    rid = storage.save_scored_signal(sig)
    assert rid is not None
    rows = storage.api_list_scored_signals(after_id=0, limit=3)
    prov = json.loads(rows[0].get("provenance_json") or "{}")
    assert prov.get("raw_exchange_ticker", {}).get("inst_id") == "ZZ-USDT"
    assert prov.get("feature_manifest_matches_builtin") is True


def test_subscriber_daily_cap_consume(storage):
    st = storage
    st.ensure_subscribers_table()
    ok, n = st.subscriber_try_consume_instant(42, cap=2)
    assert ok and n == 1
    ok2, n2 = st.subscriber_try_consume_instant(42, cap=2)
    assert ok2 and n2 == 2
    ok3, n3 = st.subscriber_try_consume_instant(42, cap=2)
    assert not ok3 and n3 == 2
    ok4, _ = st.subscriber_try_consume_instant(99, cap=0)
    assert ok4


def test_subscriber_research_quota(storage):
    st = storage
    st.ensure_subscribers_table()
    ok, n = st.subscriber_try_consume_research(7, quota=2)
    assert ok and n == 1
    ok2, n2 = st.subscriber_try_consume_research(7, quota=2)
    assert ok2 and n2 == 2
    ok3, n3 = st.subscriber_try_consume_research(7, quota=2)
    assert not ok3 and n3 == 2
    ok4, _ = st.subscriber_try_consume_research(8, quota=0)
    assert ok4


def test_api_get_exchange_announcement_by_id(storage):
    st = storage
    st.init_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.FUTURES_LISTING,
        url="https://okx.com/a1",
        published_at="2025-06-01T12:00:00Z",
        raw_title="Futures",
        token="ZZ",
    )
    aid = st.save_announcement(ann)
    assert aid and aid >= 1
    row = st.api_get_exchange_announcement_by_id(aid)
    assert row is not None
    assert row["exchange"] == "OKX"
    assert row["url"] == "https://okx.com/a1"
    assert st.api_get_exchange_announcement_by_id(999999) is None


def test_pipeline_exchange_round_snapshot_roundtrip(storage):
    st = storage
    st.init_db()
    assert st.get_pipeline_exchange_round_snapshot() is None
    st.set_pipeline_exchange_round_snapshot(
        sources={"Binance": {"ok": True, "items_fetched": 2}}
    )
    snap = st.get_pipeline_exchange_round_snapshot()
    assert snap is not None
    assert snap.get("schema_version") == 1
    assert snap.get("kind") == "exchange"
    assert snap.get("finished_at")
    src = snap.get("sources") or {}
    assert src["Binance"]["ok"] is True
    assert src["Binance"]["items_fetched"] == 2
    ep = snap.get("execution_path") or {}
    assert ep.get("auto_submit_from_pipeline") is False
    assert "mode" in ep
    assert ep.get("intent_api_path") == "/v1/execution/intents"


def test_pipeline_chain_round_snapshot_roundtrip(storage):
    st = storage
    st.init_db()
    st.set_pipeline_chain_round_snapshot(
        sources={
            "GeckoTerminal": {"ok": True, "pools_fetched": 3},
            "summary": {"pools_in_run": 3},
        }
    )
    snap = st.get_pipeline_chain_round_snapshot()
    assert snap is not None and snap.get("kind") == "chain"
    assert (snap.get("sources") or {}).get("GeckoTerminal", {}).get("pools_fetched") == 3
    ep = snap.get("execution_path") or {}
    assert ep.get("auto_submit_from_pipeline") is False
