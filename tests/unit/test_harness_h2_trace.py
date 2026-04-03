"""H-2：Harness 验证留痕 API + 可选 H-1 确认门禁。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.api.api_server import create_app
from core.intelligence.storage import Storage


@pytest.fixture(autouse=True)
def _clear_api_rate_limit_env(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE", raising=False)
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", raising=False)
    monkeypatch.delenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", raising=False)


@pytest.fixture(autouse=True)
def _database_url_for_harness_api(monkeypatch, postgres_dsn):
    monkeypatch.setenv("DATABASE_URL", postgres_dsn)


def _scenario_examples_dir() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "harness"
        / "assurance"
        / "scenarios"
        / "examples"
    )


@pytest.mark.parametrize(
    "filename",
    [
        "replay_trace_create.full.json",
        "simulation_trace_create.full.json",
        "risk_check_trace_create.full.json",
    ],
)
def test_assurance_scenario_full_json_accepted_by_api(
    monkeypatch, tmp_path, postgres_dsn, filename: str
):
    """G-03：仓库内 `*.full.json` 与当前 API 保持同步。"""
    db = tmp_path / f"scn-{filename}.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ex-json")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    path = _scenario_examples_dir() / filename
    assert path.is_file(), f"missing scenario fixture {path}"
    body = json.loads(path.read_text(encoding="utf-8"))
    with TestClient(create_app()) as client:
        r = client.post(
            "/v1/harness/verification-traces",
            json=body,
            headers={"Authorization": "Bearer ex-json"},
        )
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["trace_kind"] == body["trace_kind"]
    assert item["strategy_id"] == body["strategy_id"]
    assert item["feature_manifest_hash"] == body["feature_manifest_hash"]


def test_assurance_scenario_full_json_under_strict_input_ref(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "scn-strict.db"))
    monkeypatch.setenv("SIGNALX_API_KEY", "ex-st")
    monkeypatch.setenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", "1")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    for filename in (
        "replay_trace_create.full.json",
        "simulation_trace_create.full.json",
        "risk_check_trace_create.full.json",
    ):
        body = json.loads(
            (_scenario_examples_dir() / filename).read_text(encoding="utf-8")
        )
        with TestClient(create_app()) as client:
            r = client.post(
                "/v1/harness/verification-traces",
                json=body,
                headers={"Authorization": "Bearer ex-st"},
            )
        assert r.status_code == 200, (filename, r.text)


def test_harness_trace_crud_and_filters(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "h2.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "hk")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    st = Storage(postgres_dsn)
    st.init_signals_db()
    iid = st.intent_create(
        user_id="u",
        exchange="okx",
        symbol="BTC-USDT",
        side="buy",
        quantity="1",
        risk_checks_json="[]",
    )

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer hk"}
        r = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "risk_check",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s_demo",
                "strategy_version": 1,
                "intent_id": iid,
                "scenario_id": "scn_listing_tier_s",
                "payload": {"checks": ["spread_ok"]},
            },
            headers=h,
        )
        assert r.status_code == 200
        item = r.json()["item"]
        tid = item["trace_id"]
        assert item["trace_kind"] == "risk_check"
        assert item["intent_id"] == iid
        assert item["payload"]["checks"] == ["spread_ok"]
        assert item["payload"]["scenario_id"] == "scn_listing_tier_s"

        r404 = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "simulation",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s2",
                "intent_id": 99999,
            },
            headers=h,
        )
        assert r404.status_code == 404

        r_payload_wins = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "replay",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s3",
                "scenario_id": "ignored_when_payload_has_key",
                "payload": {"scenario_id": "payload_explicit"},
            },
            headers=h,
        )
        assert r_payload_wins.status_code == 200
        assert (
            r_payload_wins.json()["item"]["payload"]["scenario_id"]
            == "payload_explicit"
        )

        r_sim = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "simulation",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "sim_w",
                "input_ref": "fixture://listing_flow_eth_01",
                "case_version": "1.0.0",
                "notes": "dry run",
                "payload": {"engine_stub": "v2"},
            },
            headers=h,
        )
        assert r_sim.status_code == 200
        p = r_sim.json()["item"]["payload"]
        assert p["input_ref"] == "fixture://listing_flow_eth_01"
        assert p["case_version"] == "1.0.0"
        assert p["notes"] == "dry run"
        assert p["engine_stub"] == "v2"

        li = client.get(
            "/v1/harness/verification-traces",
            params={"intent_id": iid},
            headers=h,
        )
        assert li.status_code == 200
        assert len(li.json()["items"]) == 1

        one = client.get(f"/v1/harness/verification-traces/{tid}", headers=h)
        assert one.status_code == 200
        assert one.json()["item"]["strategy_id"] == "s_demo"


def test_harness_strict_input_ref_returns_400(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "strict.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "st")
    monkeypatch.setenv("SIGNALX_HARNESS_REQUIRE_INPUT_REF", "1")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer st"}
        bad = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "replay",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s",
            },
            headers=h,
        )
        assert bad.status_code == 400
        assert "input_ref" in str(
            bad.json().get("error", {}).get("detail", "")
        )

        ok = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "simulation",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s2",
                "input_ref": "fixture://ok",
            },
            headers=h,
        )
        assert ok.status_code == 200

        rc = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "risk_check",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s3",
                "payload": {"checks": ["x"]},
            },
            headers=h,
        )
        assert rc.status_code == 200


def test_storage_harness_trace_insert_rejects_unknown_kind(tmp_path, postgres_dsn):
    db = tmp_path / "hk.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    with pytest.raises(ValueError, match="trace_kind"):
        st.harness_trace_insert(
            trace_kind="audit_trail",
            feature_manifest_hash="abcdabcdabcdabcdabcdabcdabcdabcd",
            strategy_id="s",
            strategy_version=1,
        )


def test_harness_api_invalid_trace_kind_unprocessable(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "422.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "z")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        r = client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "not_a_kind",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "s",
            },
            headers={"Authorization": "Bearer z"},
        )
        assert r.status_code == 422


def test_h1_gate_blocks_confirm_without_trace(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "h1.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "g1")
    monkeypatch.setenv("SIGNALX_H1_REQUIRE_TRACE_ON_CONFIRM", "1")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer g1"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "ETH-USDT",
                "side": "sell",
                "quantity": "1",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "submit_for_confirm"},
            headers=h,
        )
        bad = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "confirm"},
            headers=h,
        )
        assert bad.status_code == 400
        assert "H-1" in str(bad.json().get("error", {}).get("detail", ""))

        client.post(
            "/v1/harness/verification-traces",
            json={
                "trace_kind": "replay",
                "feature_manifest_hash": "abcdabcdabcdabcdabcdabcdabcdabcd",
                "strategy_id": "sx",
                "intent_id": iid,
                "input_ref": "h1-gate:minimal",
            },
            headers=h,
        )
        ok = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "confirm"},
            headers=h,
        )
        assert ok.status_code == 200
        assert ok.json()["item"]["state"] == "approved"
