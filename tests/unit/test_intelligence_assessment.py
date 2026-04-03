"""002 情报：fact_ref、agreement、Storage upsert。"""

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from core.analysis.signals.scoring import ChainSignal, ScoredSignal, SignalTier
from core.foundation.value_flow import (
    run_chain_listing_analysis_phases,
    run_exchange_listing_phases,
)
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.intelligence.storage import Storage
from core.domain.facts import FactEnvelope
from core.intelligence.assessment import (
    IntelligenceAssessment,
    SourceAgreement,
    actionable_signal_view_from_exchange_listing,
    agreement_from_facts,
    announcement_fact_ref,
    build_chain_pool_assessment,
    build_exchange_listing_assessment,
    chain_ingest_source_degraded,
    fact_fingerprint,
    scored_signal_fact_ref,
    validate_fact_ref,
)
def test_validate_fact_ref_ok():
    assert validate_fact_ref("  announcement:42 \n") == "announcement:42"


@pytest.mark.parametrize(
    "bad",
    ["", "nocolon", "   ", "x" * 600],
)
def test_validate_fact_ref_rejects(bad):
    with pytest.raises(ValueError):
        validate_fact_ref(bad)


def test_fact_fingerprint_stable_order():
    a = fact_fingerprint(["b:1", "a:2"])
    b = fact_fingerprint(["a:2", "b:1"])
    assert a == b


def test_agreement_from_facts():
    assert agreement_from_facts([]) == SourceAgreement.UNKNOWN
    assert agreement_from_facts(["a:1"]) == SourceAgreement.SINGLE_SOURCE
    assert agreement_from_facts(["a:1", "b:2"]) == SourceAgreement.PARTIAL
    assert agreement_from_facts(["a:1"], source_degraded=True) == SourceAgreement.UNKNOWN


def test_announcement_fact_ref():
    assert announcement_fact_ref(7) == "announcement:7"


def test_scored_signal_fact_ref():
    assert scored_signal_fact_ref(99) == "scored_signal:99"


def test_build_chain_pool_assessment():
    a = build_chain_pool_assessment(
        scored_signal_id=3,
        symbol="x",
        chain="eth",
        token_address="0xabc",
    )
    assert a.subject_type == "chain_pool"
    assert a.fact_refs == ("scored_signal:3",)
    assert a.payload.get("source_health_factor") == 1.0


def test_build_exchange_listing_degraded_caps_confidence_and_factor():
    st = MagicMock()
    st.get_source_health.return_value = {}
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://t",
        published_at="2026-01-01T00:00:00Z",
        raw_title="r",
        token="T",
    )
    a = build_exchange_listing_assessment(
        st, ann, 99, source_degraded=True
    )
    assert a.confidence <= 0.42
    assert a.payload.get("source_health_factor") == 0.45


def test_build_exchange_listing_includes_fact_envelope_stub():
    st = MagicMock()
    st.get_source_health.return_value = {}
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://fe",
        published_at="2026-01-01T00:00:00Z",
        raw_title="r",
        token="F",
    )
    fe = FactEnvelope(
        fact_id="announcement:1",
        fact_type="listing",
        source="fabric",
        event_time=None,
        ingest_time=datetime.now(timezone.utc),
        entities={},
        payload={},
        confidence=0.88,
    )
    a = build_exchange_listing_assessment(st, ann, 1, fact_envelope=fe)
    block = a.payload.get("fact_envelope")
    assert isinstance(block, dict)
    assert block.get("fact_id") == "announcement:1"
    assert block.get("parse_confidence") == 0.88


def test_chain_ingest_source_degraded(storage: Storage):
    storage.init_db()
    storage.set_bot_meta(
        "source_health",
        json.dumps({"GeckoTerminal": {"consecutive_failures": 2}}),
    )
    assert chain_ingest_source_degraded(storage) is True


def test_actionable_signal_view_uses_assessment_confidence():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://x.example/a",
        published_at="2026-01-01T00:00:00Z",
        raw_title="r",
        token="Z",
    )
    v = actionable_signal_view_from_exchange_listing(
        exchange_signal_id=9,
        ann=ann,
        engine_block={"score": 50.0},
        fusion_block=None,
        priority_tier="B",
        intelligence_assessment_id=4,
        assessment_confidence=0.31,
    )
    assert v.confidence == pytest.approx(0.31)
    assert v.evidence.get("intelligence_assessment_id") == 4


def test_save_intelligence_assessment_upsert_id_stable(storage: Storage):
    a = IntelligenceAssessment(
        subject_type="listing",
        subject_key="FOO",
        assessment_kind="exchange_listing",
        source_agreement=SourceAgreement.SINGLE_SOURCE,
        confidence=0.8,
        fact_refs=(announcement_fact_ref(1),),
        payload={"k": 1},
    )
    r1 = storage.save_intelligence_assessment(a)
    r2 = storage.save_intelligence_assessment(
        IntelligenceAssessment(
            subject_type="listing",
            subject_key="FOO",
            assessment_kind="exchange_listing",
            source_agreement=SourceAgreement.PARTIAL,
            confidence=0.5,
            fact_refs=(announcement_fact_ref(1),),
            payload={"k": 2},
        )
    )
    assert r1.assessment_id == r2.assessment_id
    row = storage.get_intelligence_assessment_by_id(r1.assessment_id)
    assert row is not None
    assert float(row["confidence"]) == pytest.approx(0.5)
    assert row["source_agreement"] == SourceAgreement.PARTIAL.value


def test_insert_engine_signal_with_intelligence_id(storage: Storage):
    aid = storage.save_intelligence_assessment(
        IntelligenceAssessment(
            subject_type="listing",
            subject_key="BAR",
            assessment_kind="exchange_listing",
            source_agreement=SourceAgreement.UNKNOWN,
            confidence=0.3,
            fact_refs=(),
        )
    ).assessment_id
    eid = storage.insert_engine_signal(
        signal_key="k1",
        kind="TEST",
        subject_json="{}",
        severity_tier="B",
        score=50.0,
        evidence_json="[]",
        features_json=None,
        announcement_id=None,
        exchange_signal_id=None,
        url="https://example.com/x",
        intelligence_assessment_id=aid,
    )
    assert eid is not None
    with storage._connect() as conn:
        cur = storage._ex(
            conn,
            "SELECT intelligence_assessment_id FROM engine_signals WHERE id = ?",
            (int(eid),),
        )
        r = cur.fetchone()
        assert r is not None and int(r[0]) == aid


def test_run_exchange_listing_phases_i2s_links_engine(storage: Storage):
    storage.init_db()
    storage.init_signals_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://i2s-phases.example/e2e-1",
        published_at="2026-03-01T10:00:00Z",
        raw_title="t",
        token="I2SX",
    )
    aid = storage.save_announcement(ann)
    assert aid is not None
    flow = run_exchange_listing_phases(
        storage, ann, aid, {"i2s_enabled": True}, instant=False
    )
    assert flow.intelligence_assessment_id is not None
    assert flow.engine_block is not None
    eid = int(flow.engine_block["engine_signal_id"])
    row = storage.api_get_engine_signal_by_id(eid)
    assert row is not None
    assert int(row["intelligence_assessment_id"]) == int(
        flow.intelligence_assessment_id
    )
    assess = storage.get_intelligence_assessment_by_id(
        int(flow.intelligence_assessment_id)
    )
    assert assess is not None
    assert assess["subject_type"] == "exchange_listing"


def test_run_chain_listing_analysis_phases_i2s_links_scored(storage: Storage):
    storage.init_signals_db()
    cs = ChainSignal(token_address="0xi2chain", chain="ETH", symbol="ICH")
    sig = ScoredSignal(
        token_address="0xi2chain",
        chain="ETH",
        symbol="ICH",
        chain_signal=cs,
        tier=SignalTier.A,
        total_score=61.0,
        chain_score=61.0,
        x_score=0.0,
        exchange_score=0.0,
        dex_url="https://dex",
        scored_at="2026-01-01T00:00:00Z",
    )
    r = run_chain_listing_analysis_phases(storage, sig, {"i2s_enabled": True})
    assert r.scored_row_id is not None
    assert r.intelligence_assessment_id is not None
    row = storage.api_get_scored_signal_by_id(r.scored_row_id)
    assert row is not None
    assert int(row["intelligence_assessment_id"]) == int(
        r.intelligence_assessment_id
    )
    assess = storage.get_intelligence_assessment_by_id(
        int(r.intelligence_assessment_id)
    )
    assert assess is not None
    assert assess["subject_type"] == "chain_pool"


def test_run_chain_listing_analysis_phases_i2s_off(storage: Storage):
    storage.init_signals_db()
    cs = ChainSignal(token_address="0xi2off", chain="BSC", symbol="OFF")
    sig = ScoredSignal(
        token_address="0xi2off",
        chain="BSC",
        symbol="OFF",
        chain_signal=cs,
        tier=SignalTier.B,
        total_score=40.0,
        chain_score=40.0,
        x_score=0.0,
        exchange_score=0.0,
        dex_url="https://d",
        scored_at="2026-01-02T00:00:00Z",
    )
    r = run_chain_listing_analysis_phases(storage, sig, {"i2s_enabled": False})
    assert r.scored_row_id is not None
    assert r.intelligence_assessment_id is None
    row = storage.api_get_scored_signal_by_id(r.scored_row_id)
    assert row is not None
    assert row.get("intelligence_assessment_id") is None


def test_run_chain_listing_analysis_phases_no_cfg_skips_i2s(storage: Storage):
    storage.init_signals_db()
    cs = ChainSignal(token_address="0xnocfg", chain="ETH", symbol="N")
    sig = ScoredSignal(
        token_address="0xnocfg",
        chain="ETH",
        symbol="N",
        chain_signal=cs,
        tier=SignalTier.C,
        total_score=10.0,
        chain_score=10.0,
        x_score=0.0,
        exchange_score=0.0,
        dex_url="https://d",
        scored_at="2026-01-03T00:00:00Z",
    )
    r = run_chain_listing_analysis_phases(storage, sig)
    assert r.scored_row_id is not None
    assert r.intelligence_assessment_id is None


def test_run_exchange_listing_phases_i2s_off(storage: Storage):
    storage.init_db()
    storage.init_signals_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://i2s-phases.example/e2e-2",
        published_at="2026-03-01T10:00:00Z",
        raw_title="t",
        token="I2SO",
    )
    aid = storage.save_announcement(ann)
    assert aid is not None
    flow = run_exchange_listing_phases(
        storage, ann, aid, {"i2s_enabled": False}, instant=False
    )
    assert flow.intelligence_assessment_id is None
    assert flow.engine_block is not None
    eid = int(flow.engine_block["engine_signal_id"])
    row = storage.api_get_engine_signal_by_id(eid)
    assert row is not None
    assert row.get("intelligence_assessment_id") is None
