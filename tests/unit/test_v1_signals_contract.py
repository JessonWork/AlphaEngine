"""T-033: /v1/signals 响应与 `contracts/openapi-ts.yaml` UnifiedSignalItem 对齐（契约快照/形校验）。"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from core.api.api_server import create_app
from core.intelligence.storage import Storage
from core.intelligence.assessment import (
    IntelligenceAssessment,
    SourceAgreement,
    scored_signal_fact_ref,
)
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier

# 与 openapi-ts.yaml components.schemas.UnifiedSignalItem.required 一致
_UNIFIED_REQUIRED = frozenset(
    {
        "signal_ref",
        "surface_type",
        "feed",
        "title",
        "evidence",
        "row_id",
        "source_table",
    }
)

_REF_SCORED = re.compile(r"^scored:\d+$")
_REF_ENGINE = re.compile(r"^engine:\d+$")
# PRD §5：Crockford Base32，26 字符（与 `python-ulid` 字符串一致）
_ULID_RE = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$", re.IGNORECASE)
_PRD15 = frozenset(
    {
        "signal_id",
        "contract_schema_version",
        "type",
        "asset_id",
        "direction",
        "confidence",
        "horizon",
        "risk_level",
        "features",
        "valid_from",
        "valid_to",
        "provenance",
    }
)


def _assert_item_contract(item: dict) -> None:
    missing = (_UNIFIED_REQUIRED | _PRD15) - item.keys()
    assert not missing, f"missing keys: {missing} item={item!r}"
    assert _REF_SCORED.match(str(item["signal_ref"])) or _REF_ENGINE.match(
        str(item["signal_ref"])
    )
    st = item["surface_type"]
    assert st in ("flow", "event")
    fd = item["feed"]
    assert fd in ("chain", "exchange")
    if st == "flow":
        assert fd == "chain"
    else:
        assert fd == "exchange"
    assert isinstance(item["title"], str) and item["title"]
    assert isinstance(item["row_id"], int) and item["row_id"] >= 1
    assert item["source_table"] in ("scored_signals", "engine_signals")
    if item["source_table"] == "scored_signals":
        assert str(item["signal_ref"]).startswith("scored:")
        assert item["type"] == "listing_flow"
        assert item["horizon"] == "24h"
    else:
        assert str(item["signal_ref"]).startswith("engine:")
        assert item["type"] == "listing_event"
        assert item["horizon"] == "immediate"
    assert _ULID_RE.match(str(item["signal_id"])), item["signal_id"]
    assert item["signal_id"] != item["signal_ref"]
    assert item["contract_schema_version"] == 1
    assert item["direction"] in ("neutral", "long", "short")
    assert isinstance(item["confidence"], (int, float))
    assert 0.0 <= float(item["confidence"]) <= 1.0
    assert item["risk_level"] in ("low", "medium", "high")
    assert isinstance(item["features"], list)
    for f in item["features"]:
        assert set(f.keys()) >= {"name", "version", "value"}
    vt = item.get("valid_to")
    assert vt is None or isinstance(vt, str)
    if item["surface_type"] == "flow":
        vf = item.get("valid_from")
        assert vf
        assert vt
        t0 = datetime.fromisoformat(str(vf).replace("Z", "+00:00"))
        t1 = datetime.fromisoformat(str(vt).replace("Z", "+00:00"))
        assert (t1 - t0) == timedelta(hours=24)
    else:
        assert vt is None
    assert isinstance(item["provenance"], dict)
    ev = item["evidence"]
    assert isinstance(ev, list)
    for x in ev:
        assert isinstance(x, dict)
        assert "url" in x


@pytest.fixture(autouse=True)
def _clear_api_rate_limit_env(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE", raising=False)
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", raising=False)
    monkeypatch.delenv("SIGNALX_API_TRUST_PROXY", raising=False)
    monkeypatch.delenv("SIGNALX_API_KEYS", raising=False)
    monkeypatch.delenv("SIGNALX_API_REDIS_URL", raising=False)
    monkeypatch.delenv("SIGNALX_API_REDIS_KEY_PREFIX", raising=False)


@pytest.fixture(autouse=True)
def _database_url_for_signals_api(monkeypatch, postgres_dsn):
    monkeypatch.setenv("DATABASE_URL", postgres_dsn)


def test_v1_signals_envelope_and_items_contract(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "contract.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ck")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    st.save_scored_signal(
        ScoredSignal(
            token_address="0x1",
            chain="ETH",
            symbol="C",
            chain_signal=ChainSignal(
                token_address="0x1", chain="ETH", symbol="C"
            ),
            tier=SignalTier.S,
            total_score=90.0,
            chain_score=90.0,
            x_score=0.0,
            exchange_score=0.0,
            dex_url="https://dex",
            scored_at="2026-04-02T00:00:00Z",
        )
    )
    st.insert_engine_signal(
        signal_key="ck2",
        kind="EXCHANGE_LISTING",
        subject_json="{}",
        severity_tier="A",
        score=50.0,
        evidence_json="[]",
        features_json="{}",
        announcement_id=None,
        exchange_signal_id=None,
        url="https://ex",
    )

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/signals",
            params={"feed": "all", "limit": 20},
            headers={"Authorization": "Bearer ck"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["schema_version"] == 1
        assert isinstance(body["items"], list)
        assert len(body["items"]) == 2
        for it in body["items"]:
            _assert_item_contract(it)

        r2 = client.get(
            "/v1/signals",
            params={"feed": "chain"},
            headers={"Authorization": "Bearer ck"},
        )
        assert r2.status_code == 200
        for it in r2.json()["items"]:
            _assert_item_contract(it)
            assert it["surface_type"] == "flow"

        r3 = client.get(
            "/v1/signals",
            params={"feed": "exchange"},
            headers={"Authorization": "Bearer ck"},
        )
        assert r3.status_code == 200
        for it in r3.json()["items"]:
            _assert_item_contract(it)
            assert it["surface_type"] == "event"

        r_detail_scored = client.get(
            "/v1/signals/scored/1",
            headers={"Authorization": "Bearer ck"},
        )
        assert r_detail_scored.status_code == 200
        ds = r_detail_scored.json()
        assert ds["schema_version"] == 1
        _assert_item_contract(ds["item"])
        assert ds["item"]["signal_ref"] == "scored:1"

        r_detail_engine = client.get(
            "/v1/signals/engine/1",
            headers={"Authorization": "Bearer ck"},
        )
        assert r_detail_engine.status_code == 200
        de = r_detail_engine.json()
        _assert_item_contract(de["item"])
        assert de["item"]["signal_ref"] == "engine:1"

        assert (
            client.get(
                "/v1/signals/scored/999",
                headers={"Authorization": "Bearer ck"},
            ).status_code
            == 404
        )


def test_v1_signals_lookup_by_signal_id_ulid(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ulid_lookup.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ulk")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    st.save_scored_signal(
        ScoredSignal(
            token_address="0x9",
            chain="ETH",
            symbol="U",
            chain_signal=ChainSignal(
                token_address="0x9", chain="ETH", symbol="U"
            ),
            tier=SignalTier.A,
            total_score=80.0,
            chain_score=80.0,
            x_score=0.0,
            exchange_score=0.0,
            dex_url="https://dex/u",
            scored_at="2026-04-02T01:00:00Z",
        )
    )
    st.insert_engine_signal(
        signal_key="ulk-eng",
        kind="EXCHANGE_LISTING",
        subject_json='{"symbol":"UB"}',
        severity_tier="B",
        score=55.0,
        evidence_json="[]",
        features_json="{}",
        announcement_id=None,
        exchange_signal_id=None,
        url="https://ex/u",
    )
    ch_row = st.api_get_scored_signal_by_id(1)
    en_row = st.api_get_engine_signal_by_id(1)
    assert ch_row and ch_row.get("public_signal_id")
    assert en_row and en_row.get("public_signal_id")
    sulid = str(ch_row["public_signal_id"])
    eulid = str(en_row["public_signal_id"])

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ulk"}
        r_sc = client.get("/v1/signals", params={"signal_id": sulid}, headers=h)
        assert r_sc.status_code == 200
        b_sc = r_sc.json()
        assert b_sc["schema_version"] == 1
        assert "item" in b_sc and "items" not in b_sc
        _assert_item_contract(b_sc["item"])
        assert b_sc["item"]["signal_id"] == sulid
        assert b_sc["item"]["surface_type"] == "flow"

        r_en = client.get("/v1/signals", params={"signal_id": eulid}, headers=h)
        assert r_en.status_code == 200
        b_en = r_en.json()
        _assert_item_contract(b_en["item"])
        assert b_en["item"]["signal_id"] == eulid
        assert b_en["item"]["surface_type"] == "event"

        assert (
            client.get(
                "/v1/signals",
                params={"signal_id": "01ZZZZZZZZZZZZZZZZZZZZZZZZ"},
                headers=h,
            ).status_code
            == 404
        )


def _assert_intelligence_summary_shape(s: dict) -> None:
    assert int(s["intelligence_assessment_id"]) >= 1
    assert isinstance(s["source_agreement"], str) and s["source_agreement"]
    c = float(s["confidence"])
    assert 0.0 <= c <= 1.0
    assert isinstance(s.get("fact_refs"), list)


def test_v1_signals_includes_intelligence_summary_when_present(
    monkeypatch, tmp_path, postgres_dsn
):
    db = tmp_path / "intel.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "i2s")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    rid = st.save_scored_signal(
        ScoredSignal(
            token_address="0xi2s",
            chain="ETH",
            symbol="I",
            chain_signal=ChainSignal(
                token_address="0xi2s", chain="ETH", symbol="I"
            ),
            tier=SignalTier.A,
            total_score=70.0,
            chain_score=70.0,
            x_score=0.0,
            exchange_score=0.0,
            dex_url="https://dex/i",
            scored_at="2026-04-02T12:00:00Z",
        )
    )
    assert rid is not None
    aid = st.save_intelligence_assessment(
        IntelligenceAssessment(
            subject_type="chain_pool",
            subject_key="ETH:0xi2s",
            assessment_kind="chain_pool_v1",
            source_agreement=SourceAgreement.SINGLE_SOURCE,
            confidence=0.71,
            fact_refs=(scored_signal_fact_ref(int(rid)),),
            payload={"k": 1},
        )
    ).assessment_id
    st.update_scored_signal_intelligence_assessment_id(int(rid), int(aid))
    eid = st.insert_engine_signal(
        signal_key="i2s-eng",
        kind="EXCHANGE_LISTING",
        subject_json='{"symbol":"EI"}',
        severity_tier="A",
        score=60.0,
        evidence_json="[]",
        features_json="{}",
        announcement_id=None,
        exchange_signal_id=None,
        url="https://ex/i",
        intelligence_assessment_id=int(aid),
    )
    assert eid is not None

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer i2s"}
        r = client.get("/v1/signals", params={"feed": "all", "limit": 20}, headers=h)
        assert r.status_code == 200
        items = r.json()["items"]
        by_ref = {it["signal_ref"]: it for it in items}
        sc_item = by_ref.get(f"scored:{rid}")
        en_item = by_ref.get(f"engine:{eid}")
        assert sc_item and en_item
        _assert_item_contract(sc_item)
        _assert_item_contract(en_item)
        assert "intelligence_summary" in sc_item
        assert "intelligence_summary" in en_item
        _assert_intelligence_summary_shape(sc_item["intelligence_summary"])
        _assert_intelligence_summary_shape(en_item["intelligence_summary"])
        assert sc_item["intelligence_summary"]["source_agreement"] == "single_source"
        assert (
            client.get(f"/v1/signals/scored/{rid}", headers=h).json()["item"][
                "intelligence_summary"
            ]["intelligence_assessment_id"]
            == aid
        )


def test_v1_signals_empty_list_still_valid_envelope(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "empty.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ck2")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/signals",
            headers={"Authorization": "Bearer ck2"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["schema_version"] == 1
        assert body["items"] == []
