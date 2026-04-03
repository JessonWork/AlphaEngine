import uuid

import pytest
from fastapi.testclient import TestClient

from core.analysis.features.registry import builtin_feature_registry_dict
from core.api.api_server import create_app
from core.api.health_payload import health_pipeline_round_snapshot
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier
from core.intelligence.storage import Storage


@pytest.fixture(autouse=True)
def _clear_api_rate_limit_env(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE", raising=False)
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", raising=False)
    monkeypatch.delenv("SIGNALX_API_TRUST_PROXY", raising=False)
    monkeypatch.delenv("SIGNALX_API_KEYS", raising=False)
    monkeypatch.delenv("SIGNALX_API_REDIS_URL", raising=False)
    monkeypatch.delenv("SIGNALX_API_REDIS_KEY_PREFIX", raising=False)


@pytest.fixture(autouse=True)
def _database_url_for_api(monkeypatch, postgres_dsn):
    monkeypatch.setenv("DATABASE_URL", postgres_dsn)


def test_health_no_auth(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "a.db"))
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    with TestClient(create_app()) as client:
        r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data.get("ok") is True
    assert data.get("db_ok") is True
    assert data.get("rate_limit_backend") == "off"
    assert r.json().get("service") == "alphaengine"
    assert r.json().get("schema_version") == 0
    assert data.get("source_health_schema") == 1
    assert isinstance(data.get("source_health"), dict)


def test_health_includes_source_health_snapshot(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "health_sh.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_db()
    st.record_fetch_health("Binance", ok=True, items_fetched=4, new_saved=1)
    st.record_fetch_health("OKX", ok=False, error="timeout" * 50)
    with TestClient(create_app()) as client:
        r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    sh = data.get("source_health") or {}
    assert sh["Binance"]["last_items"] == 4
    assert sh["Binance"]["last_new"] == 1
    assert "last_run_at" in sh["Binance"]
    assert "timeout" in sh["OKX"]["last_error"]
    assert len(sh["OKX"]["last_error"]) <= 300
    assert sh["OKX"].get("consecutive_failures") == 1
    assert "backoff_until" in sh["OKX"]


def test_health_includes_pipeline_round_snapshots(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "pr.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_db()
    st.set_pipeline_exchange_round_snapshot(
        sources={"OKX": {"ok": False, "error": "e" * 600}}
    )
    st.set_pipeline_chain_round_snapshot(
        sources={"GeckoTerminal": {"ok": True, "pools_fetched": 1}}
    )
    with TestClient(create_app()) as client:
        r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    ex = data.get("pipeline_exchange_round") or {}
    assert ex.get("kind") == "exchange"
    err = (ex.get("sources") or {}).get("OKX", {}).get("error", "")
    assert len(err) <= 400
    ch = data.get("pipeline_chain_round") or {}
    assert ch.get("kind") == "chain"
    assert (ch.get("sources") or {}).get("GeckoTerminal", {}).get("pools_fetched") == 1
    ep = data.get("execution_path") or {}
    assert ep.get("auto_submit_from_pipeline") is False
    assert ep.get("intent_api_path") == "/v1/execution/intents"


def test_health_pipeline_round_snapshot_truncates_when_huge():
    raw = {
        "schema_version": 1,
        "kind": "exchange",
        "finished_at": "2026-01-01T00:00:00Z",
        "sources": {f"ex{i}": {"ok": False, "error": "x" * 500} for i in range(200)},
    }
    out = health_pipeline_round_snapshot(raw)
    assert out is not None
    assert out.get("truncated") is True
    assert "sources_keys" in out
    assert isinstance(out.get("sources_keys"), list)


def test_v1_requires_key(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "b.db"))
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_KEYS", raising=False)
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    with TestClient(create_app()) as client:
        r = client.get("/v1/announcements")
    assert r.status_code == 503
    assert r.json()["schema_version"] == 1
    assert r.json()["error"]["code"] == 503


def test_v1_multi_api_keys(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "mk.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEYS", "alpha,beta")
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_db()
    with TestClient(create_app()) as client:
        assert client.get(
            "/v1/announcements",
            headers={"Authorization": "Bearer alpha"},
        ).status_code == 200
        assert client.get(
            "/v1/announcements",
            headers={"Authorization": "Bearer beta"},
        ).status_code == 200
        assert client.get(
            "/v1/announcements",
            headers={"Authorization": "Bearer gamma"},
        ).status_code == 401


def test_v1_error_envelope_404(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "n404.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "z")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_db()
    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/announcements",
            params={"url": "https://nope"},
            headers={"Authorization": "Bearer z"},
        )
    assert r.status_code == 404
    assert r.json()["schema_version"] == 1
    assert r.json()["error"]["detail"] == "Not found"


def test_v1_announcements_and_signals(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "c.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "secret-test")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_db()
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://example.com/x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="List ABC",
        token="ABC",
    )
    aid = st.save_announcement(ann)
    assert aid is not None
    sid = st.record_exchange_signal(aid, "S", ann)
    assert sid >= 1

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/announcements",
            headers={"Authorization": "Bearer wrong"},
        )
        assert r.status_code == 401
        r2 = client.get(
            "/v1/announcements",
            headers={"Authorization": "Bearer secret-test"},
        )
        assert r2.status_code == 200
        body = r2.json()
        assert body["schema_version"] == 1
        assert r2.headers.get("x-alphaengine-schema-version") == "1"
        items = body["items"]
        assert len(items) == 1
        assert items[0]["exchange"] == "Binance"
        r3 = client.get(
            "/v1/exchange_signals",
            headers={"X-API-Key": "secret-test"},
        )
        assert r3.status_code == 200
        sigs = r3.json()["items"]
        assert len(sigs) == 1
        assert sigs[0]["id"] == sid
        assert sigs[0]["announcement_id"] == aid


def test_v1_exchange_signals_by_announcement_id(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ann_sig.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ann")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_db()
    ann = ExchangeAnnouncement(
        exchange="Bybit",
        event_type=EventType.SPOT_LISTING,
        url="https://bybit.com/ann/99",
        published_at="2025-08-01T10:00:00Z",
        raw_title="List Y",
        token="Y",
    )
    aid = st.save_announcement(ann)
    assert aid is not None
    esid = st.record_exchange_signal(aid, "A", ann)
    assert esid >= 1

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/exchange_signals",
            params={"announcement_id": aid},
            headers={"Authorization": "Bearer ann"},
        )
        assert r.status_code == 200
        assert r.json()["item"]["id"] == esid
        assert r.json()["item"]["priority_tier"] == "A"

        assert (
            client.get(
                "/v1/exchange_signals",
                params={"announcement_id": 999999},
                headers={"Authorization": "Bearer ann"},
            ).status_code
            == 404
        )

        assert (
            client.get(
                "/v1/exchange_signals",
                params={"announcement_id": 0},
                headers={"Authorization": "Bearer ann"},
            ).status_code
            == 400
        )


def test_v1_announcements_by_url(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "g.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "u")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_db()
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.FUTURES_LISTING,
        url="https://okx.com/support/section/123",
        published_at="2025-06-01T10:00:00Z",
        raw_title="Perp X",
        token="X",
    )
    st.save_announcement(ann)

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/announcements",
            params={"url": "  https://okx.com/support/section/123  "},
            headers={"Authorization": "Bearer u"},
        )
        assert r.status_code == 200
        assert r.json()["schema_version"] == 1
        assert r.json()["item"]["exchange"] == "OKX"

        r404 = client.get(
            "/v1/announcements",
            params={"url": "https://missing"},
            headers={"Authorization": "Bearer u"},
        )
        assert r404.status_code == 404

        r400 = client.get(
            "/v1/announcements",
            params={"url": ""},
            headers={"Authorization": "Bearer u"},
        )
        assert r400.status_code == 400


def test_api_docs_disabled_by_default(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "h.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "x")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    with TestClient(create_app()) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_api_docs_when_enabled(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "i.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "x")
    monkeypatch.setenv("SIGNALX_API_DOCS", "1")
    with TestClient(create_app()) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_v1_rate_limit_429(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "rl.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "rlkey")
    monkeypatch.setenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_db()

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer rlkey"}
        assert client.get("/v1/announcements", headers=h).status_code == 200
        assert client.get("/v1/announcements", headers=h).status_code == 200
        r3 = client.get("/v1/announcements", headers=h)
        assert r3.status_code == 429
        assert r3.headers.get("retry-after") == "60"


def test_v1_rate_limit_ip_per_forwarded_client(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "rli.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "ipk")
    monkeypatch.setenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", "1")
    monkeypatch.setenv("SIGNALX_API_TRUST_PROXY", "1")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_db()

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ipk"}
        assert (
            client.get(
                "/v1/announcements",
                headers={**h, "X-Forwarded-For": "198.51.100.1"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/v1/announcements",
                headers={**h, "X-Forwarded-For": "198.51.100.1"},
            ).status_code
            == 429
        )
        assert (
            client.get(
                "/v1/announcements",
                headers={**h, "X-Forwarded-For": "198.51.100.2"},
            ).status_code
            == 200
        )


def test_v1_chain_signals(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "d.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "k")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    cs = ChainSignal(token_address="0xz", chain="ETH", symbol="Z")
    sig = ScoredSignal(
        token_address="0xz",
        chain="ETH",
        symbol="Z",
        chain_signal=cs,
        tier=SignalTier.S,
        total_score=99.0,
        chain_score=70.0,
        x_score=20.0,
        exchange_score=9.0,
        dex_url="https://d",
        scored_at="2026-02-01T00:00:00Z",
    )
    sid = st.save_scored_signal(sig)
    assert sid is not None
    eid = st.record_chain_signal_emission(sid, sig, emit_reason="quiet_hours")
    assert eid >= 1

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/chain_signals",
            headers={"Authorization": "Bearer k"},
        )
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == eid
        assert items[0]["emit_reason"] == "quiet_hours"
        pub = items[0].get("public_signal_id")
        assert pub and len(str(pub)) >= 16
        r2 = client.get(
            "/v1/chain_signals",
            params={"signal_id": pub},
            headers={"Authorization": "Bearer k"},
        )
        assert r2.status_code == 200
        assert r2.json()["item"]["id"] == eid


def test_v1_chain_signals_by_scored_signal_id(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ch_sc.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "cs")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    cs = ChainSignal(token_address="0xq", chain="ETH", symbol="Q")
    sig = ScoredSignal(
        token_address="0xq",
        chain="ETH",
        symbol="Q",
        chain_signal=cs,
        tier=SignalTier.S,
        total_score=88.0,
        chain_score=60.0,
        x_score=20.0,
        exchange_score=8.0,
        dex_url="https://q",
        scored_at="2026-04-01T00:00:00Z",
    )
    rid = st.save_scored_signal(sig)
    assert rid is not None
    eid = st.record_chain_signal_emission(rid, sig, emit_reason="telegram")

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/chain_signals",
            params={"scored_signal_id": rid},
            headers={"Authorization": "Bearer cs"},
        )
        assert r.status_code == 200
        assert r.json()["item"]["id"] == eid
        assert r.json()["item"]["scored_signal_id"] == rid

        assert (
            client.get(
                "/v1/chain_signals",
                params={"scored_signal_id": 999999},
                headers={"Authorization": "Bearer cs"},
            ).status_code
            == 404
        )
        assert (
            client.get(
                "/v1/chain_signals",
                params={"scored_signal_id": 0},
                headers={"Authorization": "Bearer cs"},
            ).status_code
            == 400
        )
        row = st.api_get_chain_signal_by_id(eid)
        assert row and row.get("public_signal_id")
        assert (
            client.get(
                "/v1/chain_signals",
                params={
                    "signal_id": row["public_signal_id"],
                    "scored_signal_id": rid,
                },
                headers={"Authorization": "Bearer cs"},
            ).status_code
            == 400
        )


def test_v1_scored_signals(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "e.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "sk")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()

    sig = ScoredSignal(
        token_address="0xs",
        chain="BSC",
        symbol="S",
        chain_signal=ChainSignal(token_address="0xs", chain="BSC", symbol="S"),
        tier=SignalTier.B,
        total_score=40.0,
        chain_score=30.0,
        x_score=5.0,
        exchange_score=5.0,
        dex_url="https://b",
        scored_at="2026-03-01T00:00:00Z",
    )
    rid = st.save_scored_signal(sig)
    assert rid is not None

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/scored_signals",
            headers={"Authorization": "Bearer sk"},
        )
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == rid
        assert items[0]["tier"] == "B"
        assert items[0]["token_address"] == "0xs"


def test_v1_scored_signals_lookup(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "f.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "lk")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    sig = ScoredSignal(
        token_address="0xAbC",
        chain="ETH",
        symbol="T",
        chain_signal=ChainSignal(token_address="0xAbC", chain="ETH", symbol="T"),
        tier=SignalTier.A,
        total_score=60.0,
        chain_score=40.0,
        x_score=10.0,
        exchange_score=10.0,
        dex_url="https://x",
        scored_at="2026-03-02T00:00:00Z",
    )
    st.save_scored_signal(sig)

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/scored_signals",
            params={"chain": "eth", "token_address": "0xabc"},
            headers={"Authorization": "Bearer lk"},
        )
        assert r.status_code == 200
        assert r.json()["item"]["tier"] == "A"
        assert r.json()["item"]["symbol"] == "T"

        r_bad = client.get(
            "/v1/scored_signals",
            params={"chain": "eth"},
            headers={"Authorization": "Bearer lk"},
        )
        assert r_bad.status_code == 400

        r404 = client.get(
            "/v1/scored_signals",
            params={"chain": "ETH", "address": "0x000"},
            headers={"Authorization": "Bearer lk"},
        )
        assert r404.status_code == 404

        rid = r.json()["item"]["id"]
        r_id = client.get(
            "/v1/scored_signals",
            params={"scored_signal_id": rid},
            headers={"Authorization": "Bearer lk"},
        )
        assert r_id.status_code == 200
        assert r_id.json()["item"]["id"] == rid

        assert (
            client.get(
                "/v1/scored_signals",
                params={"scored_signal_id": 999999},
                headers={"Authorization": "Bearer lk"},
            ).status_code
            == 404
        )
        assert (
            client.get(
                "/v1/scored_signals",
                params={"scored_signal_id": 0},
                headers={"Authorization": "Bearer lk"},
            ).status_code
            == 400
        )


def test_v1_engine_signals(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "eng_api.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ek")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    eid = st.insert_engine_signal(
        signal_key="k1",
        kind="EXCHANGE_LISTING",
        subject_json="{}",
        severity_tier="A",
        score=55.0,
        evidence_json="[]",
        features_json="{}",
        announcement_id=1,
        exchange_signal_id=2,
        url="https://x",
    )
    assert eid is not None

    with TestClient(create_app()) as client:
        r = client.get(
            "/v1/engine_signals",
            headers={"Authorization": "Bearer ek"},
        )
        assert r.status_code == 200
        assert len(r.json()["items"]) == 1
        r1 = client.get(
            "/v1/engine_signals",
            params={"engine_signal_id": eid},
            headers={"Authorization": "Bearer ek"},
        )
        assert r1.status_code == 200
        assert r1.json()["item"]["signal_key"] == "k1"

        assert (
            client.get(
                "/v1/engine_signals",
                params={"engine_signal_id": 999999},
                headers={"Authorization": "Bearer ek"},
            ).status_code
            == 404
        )
        assert (
            client.get(
                "/v1/engine_signals",
                params={"engine_signal_id": 0},
                headers={"Authorization": "Bearer ek"},
            ).status_code
            == 400
        )


def test_v1_signals_unified(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "uni.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "uk")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)

    st = Storage(postgres_dsn)
    st.init_signals_db()
    sid = st.save_scored_signal(
        ScoredSignal(
            token_address="0xa",
            chain="ETH",
            symbol="U",
            chain_signal=ChainSignal(
                token_address="0xa", chain="ETH", symbol="U"
            ),
            tier=SignalTier.A,
            total_score=50.0,
            chain_score=50.0,
            x_score=0.0,
            exchange_score=0.0,
            dex_url="https://dex.example",
            scored_at="2026-04-01T12:00:00Z",
        )
    )
    assert sid is not None
    eid = st.insert_engine_signal(
        signal_key="ek",
        kind="EXCHANGE_LISTING",
        subject_json='{"symbol":"UB"}',
        severity_tier="B",
        score=40.0,
        evidence_json="[]",
        features_json="{}",
        announcement_id=None,
        exchange_signal_id=None,
        url="https://ex.example/a",
    )
    assert eid is not None

    with TestClient(create_app()) as client:
        r_bad = client.get(
            "/v1/signals",
            params={"feed": "nope"},
            headers={"Authorization": "Bearer uk"},
        )
        assert r_bad.status_code == 400

        r_all = client.get(
            "/v1/signals",
            params={"limit": 10, "feed": "all"},
            headers={"Authorization": "Bearer uk"},
        )
        assert r_all.status_code == 200
        body = r_all.json()
        assert body["schema_version"] == 1
        assert len(body["items"]) == 2
        kinds = {(x["surface_type"], x["feed"]) for x in body["items"]}
        assert kinds == {("flow", "chain"), ("event", "exchange")}

        r_chain = client.get(
            "/v1/signals",
            params={"feed": "chain", "chain": "eth"},
            headers={"Authorization": "Bearer uk"},
        )
        assert r_chain.status_code == 200
        assert len(r_chain.json()["items"]) == 1
        assert r_chain.json()["items"][0]["signal_ref"] == f"scored:{sid}"

        r_chain_empty = client.get(
            "/v1/signals",
            params={"feed": "chain", "chain": "BSC"},
            headers={"Authorization": "Bearer uk"},
        )
        assert r_chain_empty.status_code == 200
        assert r_chain_empty.json()["items"] == []

        r_ex = client.get(
            "/v1/signals",
            params={"feed": "exchange"},
            headers={"Authorization": "Bearer uk"},
        )
        assert r_ex.status_code == 200
        assert len(r_ex.json()["items"]) == 1
        assert r_ex.json()["items"][0]["kind"] == "EXCHANGE_LISTING"


def test_v1_backtests_create_and_get(monkeypatch, tmp_path, postgres_dsn):
    import json as _json

    db = tmp_path / "btapi.db"
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "0")
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "bk")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = _json.dumps({"var": "a"})
    st.strategy_create(strategy_id="api-s", version=2, entry_expr=ex, exit_expr=ex)

    with TestClient(create_app()) as client:
        r = client.post(
            "/v1/backtests",
            json={
                "strategy_id": "api-s",
                "strategy_version": 2,
                "feature_manifest_hash": "0" * 16,
            },
            headers={"Authorization": "Bearer bk"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["schema_version"] == 1
        item = body["item"]
        assert item["status"] == "succeeded"
        assert item["metrics"]["kernel"] == "placeholder_synthetic_v1"
        rid = item["id"]
        g = client.get(
            f"/v1/backtests/{rid}",
            headers={"Authorization": "Bearer bk"},
        )
        assert g.status_code == 200
        assert g.json()["item"]["id"] == rid

        n = client.post(
            "/v1/backtests",
            json={
                "strategy_id": "nope",
                "strategy_version": 1,
                "feature_manifest_hash": "1" * 16,
            },
            headers={"Authorization": "Bearer bk"},
        )
        assert n.status_code == 404


def test_v1_strategies_and_backtests_list(monkeypatch, tmp_path, postgres_dsn):
    import json as _json

    db = tmp_path / "stbtlist.db"
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "0")
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "sl")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = _json.dumps({"==": [1, 1]})
    st.strategy_create(strategy_id="list-s", version=1, entry_expr=ex, exit_expr=ex)

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer sl"}
        rs = client.get("/v1/strategies", headers=h)
        assert rs.status_code == 200
        items = rs.json()["items"]
        assert len(items) == 1
        assert items[0]["strategy_id"] == "list-s"
        assert items[0]["version"] == 1

        one = client.get("/v1/strategies/list-s", headers=h)
        assert one.status_code == 200
        assert one.json()["item"]["strategy_id"] == "list-s"

        missing = client.get("/v1/strategies/nope", headers=h)
        assert missing.status_code == 404

        r = client.post(
            "/v1/backtests",
            json={
                "strategy_id": "list-s",
                "strategy_version": 1,
                "feature_manifest_hash": "2" * 16,
            },
            headers=h,
        )
        assert r.status_code == 200
        run_id = r.json()["item"]["id"]

        lb = client.get("/v1/backtests", headers=h)
        assert lb.status_code == 200
        bitems = lb.json()["items"]
        assert len(bitems) >= 1
        assert bitems[0]["id"] == run_id

        lf = client.get("/v1/backtests", params={"strategy_id": "list-s"}, headers=h)
        assert lf.status_code == 200
        assert len(lf.json()["items"]) >= 1


def test_v1_backtests_builtin_feature_manifest_hash_aligns_with_registry(
    monkeypatch, tmp_path, postgres_dsn,
):
    """盒 2：内置注册表算出的 feature_manifest_hash 与 POST /v1/backtests 可端到端一致。"""
    import json as _json

    reg = builtin_feature_registry_dict()
    manifest_h = reg["feature_manifest_hash"]
    assert len(manifest_h) == 64

    db = tmp_path / "bt-builtin.db"
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "0")
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "bk2")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = _json.dumps({"var": "a"})
    st.strategy_create(
        strategy_id="reg-align", version=1, entry_expr=ex, exit_expr=ex
    )

    with TestClient(create_app()) as client:
        r = client.post(
            "/v1/backtests",
            json={
                "strategy_id": "reg-align",
                "strategy_version": 1,
                "feature_manifest_hash": manifest_h,
            },
            headers={"Authorization": "Bearer bk2"},
        )
    assert r.status_code == 200
    item = r.json()["item"]
    assert item["feature_manifest_hash"] == manifest_h
    assert item["status"] == "succeeded"
    assert item["metrics"]["feature_manifest_matches_builtin"] is True
    assert item["metrics"]["feature_manifest_builtin_hash"] == manifest_h


def test_agent_invoke_t050(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ag.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-key")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_signals_db()
    sid = st.save_scored_signal(
        ScoredSignal(
            token_address="0xab",
            chain="ETH",
            symbol="AG",
            chain_signal=ChainSignal(
                token_address="0xab", chain="ETH", symbol="AG"
            ),
            tier=SignalTier.A,
            total_score=50.0,
            chain_score=50.0,
            x_score=0.0,
            exchange_score=0.0,
            dex_url="https://dex.example/ag",
            scored_at="2026-04-01T12:00:00Z",
        )
    )
    assert sid is not None

    with TestClient(create_app()) as client:
        assert client.post("/agent/invoke", json={"tool": "search_signals"}).status_code == 401

        bad = client.post(
            "/agent/invoke",
            json={"tool": "other"},
            headers={"Authorization": "Bearer ag-key"},
        )
        assert bad.status_code == 400
        detail = bad.json()["error"]["detail"]
        assert (
            "search_signals" in detail
            and "list_feature_definitions" in detail
            and "submit_backtest" in detail
        )

        bad_feed = client.post(
            "/agent/invoke",
            json={"tool": "search_signals", "arguments": {"feed": "nope"}},
            headers={"Authorization": "Bearer ag-key"},
        )
        assert bad_feed.status_code == 400

        g = client.get(
            "/v1/signals",
            params={"limit": 10, "feed": "chain", "chain": "eth"},
            headers={"Authorization": "Bearer ag-key"},
        )
        assert g.status_code == 200
        inv = client.post(
            "/agent/invoke",
            json={
                "tool": "search_signals",
                "arguments": {"limit": 10, "feed": "chain", "chain": "eth"},
            },
            headers={"Authorization": "Bearer ag-key"},
        )
        assert inv.status_code == 200
        assert inv.headers.get("x-alphaengine-schema-version") == "1"
        body = inv.json()
        assert body["schema_version"] == 1
        assert body["route"] == "tool:search_signals"
        assert "audit" in body

        uuid.UUID(body["audit"]["agent_turn_id"])
        assert body["audit"]["mode"] == "stub"
        assert body["audit"]["stub_tool"] == "search_signals"
        assert body["audit"]["tool_results_count"] == 1
        assert body["tool_results"][0]["tool"] == "search_signals"
        assert body["tool_results"][0]["ok"] is True
        assert body["tool_results"][0]["data"] == g.json()
        assert body["tool_results"][0]["data"]["items"][0]["signal_ref"] == f"scored:{sid}"
        assert "Retrieved 1" in body["assistant"]["content"]

        row1 = st.api_get_scored_signal_by_id(int(sid))
        sulid = row1.get("public_signal_id") if row1 else None
        assert sulid
        g1 = client.get(
            "/v1/signals",
            params={"signal_id": str(sulid)},
            headers={"Authorization": "Bearer ag-key"},
        )
        assert g1.status_code == 200
        inv1 = client.post(
            "/agent/invoke",
            json={
                "tool": "search_signals",
                "arguments": {"signal_id": str(sulid)},
            },
            headers={"Authorization": "Bearer ag-key"},
        )
        assert inv1.status_code == 200
        assert inv1.json()["tool_results"][0]["data"] == g1.json()
        assert "signal_id=" in inv1.json()["assistant"]["content"]

        missing = client.post(
            "/agent/invoke",
            json={
                "tool": "search_signals",
                "arguments": {
                    "signal_id": "01ZZZZZZZZZZZZZZZZZZZZZZZZ"
                },
            },
            headers={"Authorization": "Bearer ag-key"},
        )
        assert missing.status_code == 404

        feat = client.post(
            "/agent/invoke",
            json={"tool": "list_feature_definitions", "arguments": {}},
            headers={"Authorization": "Bearer ag-key"},
        )
        assert feat.status_code == 200
        fb = feat.json()
        assert fb["route"] == "tool:list_feature_definitions"
        assert fb["tool_results"][0]["tool"] == "list_feature_definitions"
        fd = fb["tool_results"][0]["data"]
        assert fd["schema_version"] == 1
        assert "feature_manifest_hash" in fd and len(fd["feature_manifest_hash"]) == 64
        assert fd["count"] == len(fd["items"]) == 2
        assert {x["feature_id"] for x in fd["items"]} == {
            "raw.exchange.ticker",
            "feat.return_1bar",
        }


def test_agent_invoke_submit_backtest(monkeypatch, tmp_path, postgres_dsn):
    import json as _json

    db = tmp_path / "ag-bt.db"
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "0")
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-bt")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = _json.dumps({"var": "a"})
    st.strategy_create(
        strategy_id="st-agent", version=1, entry_expr=ex, exit_expr=ex
    )

    with TestClient(create_app()) as client:
        bad_arg = client.post(
            "/agent/invoke",
            json={"tool": "submit_backtest", "arguments": {"strategy_id": ""}},
            headers={"Authorization": "Bearer ag-bt"},
        )
        assert bad_arg.status_code == 400

        miss = client.post(
            "/agent/invoke",
            json={
                "tool": "submit_backtest",
                "arguments": {
                    "strategy_id": "nope",
                    "strategy_version": 1,
                    "feature_manifest_hash": "0" * 16,
                },
            },
            headers={"Authorization": "Bearer ag-bt"},
        )
        assert miss.status_code == 404

        inv = client.post(
            "/agent/invoke",
            json={
                "tool": "submit_backtest",
                "arguments": {
                    "strategy_id": "st-agent",
                    "strategy_version": 1,
                    "feature_manifest_hash": "0" * 16,
                },
            },
            headers={"Authorization": "Bearer ag-bt"},
        )
        assert inv.status_code == 200
        b = inv.json()
        assert b["route"] == "tool:submit_backtest"
        assert b["audit"]["stub_tool"] == "submit_backtest"
        assert b["audit"]["tool_results_count"] == 1
        data = b["tool_results"][0]["data"]
        assert data["schema_version"] == 1
        assert data["item"]["strategy_id"] == "st-agent"
        assert data["item"]["status"] == "succeeded"
        assert "Backtest run id=" in b["assistant"]["content"]


def test_agent_invoke_stub_requires_tool(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "ag-stub-miss.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-miss")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        r = client.post(
            "/agent/invoke",
            json={"mode": "stub", "tool": ""},
            headers={"Authorization": "Bearer ag-miss"},
        )
    assert r.status_code == 422
    err = r.json()["error"]["detail"]
    assert any("stub mode requires" in str(x.get("msg", "")) for x in err)


def test_agent_invoke_chat_platform(monkeypatch, tmp_path, postgres_dsn):
    from unittest.mock import AsyncMock, MagicMock, patch

    db = tmp_path / "ag-chat.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-chat")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": "Use search_signals for unified rows.",
                            "tool_calls": None,
                        }
                    }
                ]
            }

    mock_cm = MagicMock()
    mock_cm.post = AsyncMock(return_value=_Resp())
    mock_cm.__aenter__ = AsyncMock(return_value=mock_cm)
    mock_cm.__aexit__ = AsyncMock(return_value=False)

    with TestClient(create_app()) as client, patch(
        "harness.runtime.agent.openai_tool_loop.httpx.AsyncClient", return_value=mock_cm
    ):
        inv = client.post(
            "/agent/invoke",
            json={
                "mode": "chat",
                "messages": [
                    {"role": "user", "content": "How do I list signals?"},
                ],
            },
            headers={"Authorization": "Bearer ag-chat"},
        )
    assert inv.status_code == 200
    body = inv.json()
    assert body["route"] == "chat:platform"
    assert body["assistant"]["role"] == "assistant"
    assert "search_signals" in body["assistant"]["content"].lower()
    assert body["tool_results"] == []

    uuid.UUID(body["audit"]["agent_turn_id"])
    assert body["audit"]["mode"] == "chat"
    assert body["audit"]["chat_messages_received"] == 1
    assert body["audit"]["tool_results_count"] == 0


def test_agent_invoke_chat_unavailable_without_key(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ag-chat503.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-503")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        inv = client.post(
            "/agent/invoke",
            json={
                "mode": "chat",
                "messages": [{"role": "user", "content": "Hi"}],
            },
            headers={"Authorization": "Bearer ag-503"},
        )
    assert inv.status_code == 503


def test_agent_invoke_chat_messages_over_limit_422(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ag-chat-cap.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-cap")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    msgs = [{"role": "user", "content": f"m{i}"} for i in range(49)]
    with TestClient(create_app()) as client:
        r = client.post(
            "/agent/invoke",
            json={"mode": "chat", "messages": msgs},
            headers={"Authorization": "Bearer ag-cap"},
        )
    assert r.status_code == 422


def test_agent_invoke_chat_last_turn_must_be_user_422(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ag-chat-order.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ag-order")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        r = client.post(
            "/agent/invoke",
            json={
                "mode": "chat",
                "messages": [
                    {"role": "user", "content": "Hi"},
                    {"role": "assistant", "content": "Hello"},
                ],
            },
            headers={"Authorization": "Bearer ag-order"},
        )
    assert r.status_code == 422


def test_agent_invoke_daily_quota_429(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "agq.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "quota-key")
    monkeypatch.setenv("SIGNALX_AGENT_DAILY_LIMIT_PER_KEY", "2")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    payload = {"tool": "search_signals", "arguments": {"limit": 5, "feed": "all"}}
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer quota-key"}
        assert client.post("/agent/invoke", json=payload, headers=h).status_code == 200
        assert client.post("/agent/invoke", json=payload, headers=h).status_code == 200
        r3 = client.post("/agent/invoke", json=payload, headers=h)
    assert r3.status_code == 429
    assert r3.json()["error"]["code"] == 429
    assert r3.headers.get("retry-after") == "86400"
