"""Signal engine v1: exchange scoring (deterministic, no LLM)."""
import json
from datetime import datetime, timezone
import pytest

from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.intelligence.assessment import (
    IntelligenceAssessment,
    SourceAgreement,
    announcement_fact_ref,
)
from core.analysis.signals.engine import (
    EngineConfig,
    compute_exchange_score,
    engine_merge_key,
    event_type_to_engine_kind,
    persist_exchange_engine_signal,
    severity_from_score,
    stable_signal_key,
)
from core.intelligence.storage import Storage


def test_stable_signal_key_stable():
    k1 = stable_signal_key("EXCHANGE_LISTING", "https://a.com/x")
    k2 = stable_signal_key("EXCHANGE_LISTING", "https://a.com/x")
    k3 = stable_signal_key("EXCHANGE_DELISTING", "https://a.com/x")
    assert k1 == k2
    assert k1 != k3


def test_event_kind_mapping():
    ann_l = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.FUTURES_LISTING,
        url="u",
        published_at="2026-01-01T00:00:00Z",
        raw_title="t",
    )
    assert event_type_to_engine_kind(ann_l.event_type) == "EXCHANGE_FUTURES_LISTING"


def test_binance_listing_scores_higher_than_unknown_exchange():
    cfg = EngineConfig.defaults()
    now = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    ann_b = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://b",
        published_at="2026-01-15T11:00:00+00:00",
        raw_title="x",
        token="X",
    )
    ann_u = ExchangeAnnouncement(
        exchange="UnknownX",
        event_type=EventType.SPOT_LISTING,
        url="https://u",
        published_at="2026-01-15T11:00:00+00:00",
        raw_title="x",
        token="X",
    )
    sb, _ = compute_exchange_score(ann_b, cfg, now=now)
    su, _ = compute_exchange_score(ann_u, cfg, now=now)
    assert sb > su


def test_okx_daily_return_blend_no_effect_when_weight_zero(monkeypatch):
    monkeypatch.delenv("SIGNALX_ENGINE_OKX_SCORE_WEIGHT", raising=False)
    cfg = EngineConfig.defaults()
    now = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://b",
        published_at="2026-01-15T11:00:00+00:00",
        raw_title="x",
        token="X",
    )
    s0, f0 = compute_exchange_score(ann, cfg, now=now)
    s1, f1 = compute_exchange_score(ann, cfg, now=now, okx_daily_return=0.2)
    assert s0 == s1
    assert "okx_score_blend_weight" not in f1


def test_okx_daily_return_blend_bumps_on_positive_return(monkeypatch):
    monkeypatch.setenv("SIGNALX_ENGINE_OKX_SCORE_WEIGHT", "0.1")
    cfg = EngineConfig.defaults()
    now = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://b",
        published_at="2026-01-15T11:00:00+00:00",
        raw_title="x",
        token="X",
    )
    s0, _ = compute_exchange_score(ann, cfg, now=now)
    s1, f1 = compute_exchange_score(ann, cfg, now=now, okx_daily_return=0.1)
    assert s1 > s0
    assert f1.get("okx_score_blend_weight") == 0.1
    assert "f_okx_return_factor" in f1


def test_severity_cutoffs():
    assert severity_from_score(85.0, {"S": 70, "A": 50, "B": 35}) == "S"
    assert severity_from_score(60.0, {"S": 70, "A": 50, "B": 35}) == "A"
    assert severity_from_score(40.0, {"S": 70, "A": 50, "B": 35}) == "B"
    assert severity_from_score(10.0, {"S": 70, "A": 50, "B": 35}) == "C"


def test_persist_inserts_row(tmp_path, postgres_dsn):
    db = tmp_path / "eng.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://okx.com/a",
        published_at="2026-03-01T10:00:00Z",
        raw_title="list Q",
        token="Q",
    )
    block = persist_exchange_engine_signal(st, ann, 10, 20, "S", cfg=EngineConfig.defaults())
    assert block is not None
    assert block["kind"] == "EXCHANGE_LISTING"
    assert block.get("merged") is False
    assert "engine_signal_id" in block
    assert block.get("public_signal_id")
    rows = st.api_list_engine_signals(after_id=0, limit=10)
    assert len(rows) == 1
    one = st.api_get_engine_signal_by_id(block["engine_signal_id"])
    assert one is not None
    assert json.loads(one["subject_json"])["token"] == "Q"
    feat = json.loads(one["features_json"] or "{}")
    prov = feat.get("feature_provenance") or {}
    assert prov.get("pipeline_segment") == "exchange_engine_v1"
    assert prov.get("feature_manifest_matches_builtin") is False
    assert prov.get("feature_manifest_applied_count") == 0
    assert "feature_manifest_applied_hash" in prov
    assert "feature_manifest_builtin_hash" in prov


def test_duplicate_signal_key_returns_none(tmp_path, postgres_dsn):
    db = tmp_path / "eng2.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ann = ExchangeAnnouncement(
        exchange="Bybit",
        event_type=EventType.SPOT_LISTING,
        url="https://same.url",
        published_at="2026-03-01T10:00:00Z",
        raw_title="a",
        token="A",
    )
    no_merge = EngineConfig.defaults()
    no_merge.merge_window_minutes = 0.0
    assert persist_exchange_engine_signal(st, ann, 1, 1, "S", cfg=no_merge) is not None
    assert persist_exchange_engine_signal(st, ann, 2, 2, "S", cfg=no_merge) is None


def test_merge_same_subject_in_window(tmp_path, postgres_dsn):
    db = tmp_path / "eng_merge.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    cfg = EngineConfig.defaults()
    cfg.merge_window_minutes = 120.0
    ann1 = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://binance.com/a1",
        published_at="2026-03-20T10:00:00Z",
        raw_title="t1",
        token="MERGE",
    )
    ann2 = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://binance.com/a2",
        published_at="2026-03-20T10:05:00Z",
        raw_title="t2",
        token="MERGE",
    )
    k = event_type_to_engine_kind(ann1.event_type)
    assert engine_merge_key(k, ann1) == engine_merge_key(k, ann2)
    i2s_merge = st.save_intelligence_assessment(
        IntelligenceAssessment(
            subject_type="listing",
            subject_key="MERGE:TEST",
            assessment_kind="exchange_listing",
            source_agreement=SourceAgreement.SINGLE_SOURCE,
            confidence=0.55,
            fact_refs=(announcement_fact_ref(2),),
        )
    ).assessment_id
    r1 = persist_exchange_engine_signal(st, ann1, 1, 101, "S", cfg=cfg)
    r2 = persist_exchange_engine_signal(
        st,
        ann2,
        2,
        102,
        "S",
        cfg=cfg,
        intelligence_assessment_id=i2s_merge,
    )
    assert r1 is not None and r1.get("merged") is False
    assert r2 is not None and r2.get("merged") is True
    assert r1["engine_signal_id"] == r2["engine_signal_id"]
    rows = st.api_list_engine_signals(after_id=0, limit=10)
    assert len(rows) == 1
    ev = json.loads(rows[0]["evidence_json"])
    assert len(ev) == 2
    assert rows[0]["url"] == ann2.url
    assert int(rows[0]["intelligence_assessment_id"]) == int(i2s_merge)


def test_persist_enriches_okx_builtin_when_flag_on(tmp_path, monkeypatch, postgres_dsn):
    monkeypatch.setenv("SIGNALX_ENGINE_OKX_FEATURES", "1")
    monkeypatch.setenv("SIGNALX_ENGINE_OKX_SCORE_WEIGHT", "0.1")

    def _fake_ticker(*, inst_id: str, **kwargs):
        from core.intelligence.ingestion.fetchers.ticker_snapshot import (
            RawTickerSnapshot,
        )

        return RawTickerSnapshot(inst_id=inst_id, last="2.5", ts_ms="1000")

    def _fake_candles(**kwargs):
        return [
            ["1", "1", "1", "1", "100", "0", "", "", "1"],
            ["2", "1", "1", "1", "110", "0", "", "", "1"],
        ]

    monkeypatch.setattr(
        "core.analysis.signals.okx_builtin_bundle.fetch_okx_ticker_sync",
        _fake_ticker,
    )
    monkeypatch.setattr(
        "core.analysis.signals.okx_builtin_bundle.okx_fetch_candles_sync",
        _fake_candles,
    )

    db = tmp_path / "eng_okx.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://okx.com/b",
        published_at=" 2026-03-01T10:00:00Z ",
        raw_title="list Z",
        token="Z",
    )
    block = persist_exchange_engine_signal(st, ann, 11, 22, "S")
    assert block is not None
    one = st.api_get_engine_signal_by_id(block["engine_signal_id"])
    feat = json.loads(one["features_json"] or "{}")
    assert "raw_exchange_ticker" in feat
    assert feat.get("feat_return_1bar") is not None
    prov = feat.get("feature_provenance") or {}
    assert prov.get("feature_manifest_applied_count") == 2
    assert prov.get("feature_manifest_matches_builtin") is True
    assert feat.get("okx_score_blend_weight") == 0.1


def test_load_engine_config_from_json(tmp_path, monkeypatch):
    p = tmp_path / "cfg.json"
    p.write_text(
        json.dumps(
            {
                "exchange_source": {"WeirdEx": 0.9},
                "severities": {"S": 80.0},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SIGNALX_ENGINE_CONFIG", str(p))
    from core.analysis.signals.engine import load_engine_config

    c = load_engine_config()
    assert c.exchange_source["WeirdEx"] == 0.9
    assert c.severities["S"] == 80.0
