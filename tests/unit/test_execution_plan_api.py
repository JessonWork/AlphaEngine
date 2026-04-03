"""执行计划 / OMS / 终局快照 API（须 PostgreSQL，与 Storage DSN 一致）。"""
from __future__ import annotations

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from core.api.api_server import create_app
from core.intelligence.storage import Storage
from core.platform.audit import PhaseAuditBuffer

pytestmark = pytest.mark.postgres


def _truthy_env(key: str) -> bool:
    v = (os.environ.get(key) or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _postgres_test_dsn() -> str:
    explicit = (os.environ.get("ALPHAENGINE_TEST_DATABASE_URL") or "").strip()
    if explicit:
        return explicit
    if _truthy_env("ALPHAENGINE_PG_TESTS_USE_DATABASE_URL"):
        return (os.environ.get("DATABASE_URL") or "").strip()
    return ""


def _postgres_reachable(dsn: str) -> bool:
    try:
        with psycopg.connect(dsn, connect_timeout=3):
            pass
        return True
    except OperationalError:
        return False


@pytest.fixture(autouse=True)
def _clear_api_rate_limit_env(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE", raising=False)
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", raising=False)
    monkeypatch.delenv("SIGNALX_AGENT_DAILY_LIMIT_PER_KEY", raising=False)


@pytest.fixture
def pg_dsn(monkeypatch):
    dsn = _postgres_test_dsn()
    if not dsn:
        pytest.skip(
            "无 PG DSN：设置 ALPHAENGINE_TEST_DATABASE_URL，或 "
            "ALPHAENGINE_PG_TESTS_USE_DATABASE_URL=1 且配置 DATABASE_URL"
        )
    low = dsn.lower()
    if not (low.startswith("postgresql://") or low.startswith("postgres://")):
        pytest.skip("DSN 须为 postgresql:// 或 postgres://")
    if not _truthy_env("ALPHAENGINE_PG_TESTS_STRICT") and not _postgres_reachable(
        dsn
    ):
        pytest.skip(
            "PostgreSQL 不可达（3s）：请启动测库（infra/postgres/）或检查 "
            "ALPHAENGINE_TEST_DATABASE_URL / DATABASE_URL；若须强校验可设 "
            "ALPHAENGINE_PG_TESTS_STRICT=1"
        )
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.delenv("DB_PATH", raising=False)
    return dsn


def test_get_execution_plan_404_until_mark_planned(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep1")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep1"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "BTC-USDT",
                "side": "buy",
                "quantity": "0.001",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "submit_for_confirm"},
            headers=h,
        )
        client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "confirm"},
            headers=h,
        )
        miss = client.get(
            f"/v1/execution/intents/{iid}/execution-plan", headers=h
        )
        assert miss.status_code == 404


def test_execution_plan_after_mark_planned(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep2")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep2"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "binance",
                "symbol": "BTCUSDT",
                "side": "buy",
                "quantity": "0.01",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "submit_for_confirm"},
            headers=h,
        )
        client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "confirm"},
            headers=h,
        )
        mp = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "mark_execution_planned"},
            headers=h,
        )
        assert mp.status_code == 200
        assert mp.json()["item"]["state"] == "execution_planned"

        gp = client.get(
            f"/v1/execution/intents/{iid}/execution-plan", headers=h
        )
        assert gp.status_code == 200
        item = gp.json()["item"]
        assert item["intent_id"] == iid
        assert item["plan"].get("execution_plan_id")
        assert item["plan"]["parent_intent_id"] == str(iid)
        assert item["risk_verdict"].get("decision") in (
            "approve",
            "amend",
            "reject",
        )


def test_phase_audit_buffer_persist(pg_dsn):
    st = Storage(pg_dsn)
    st.init_db()
    st.init_signals_db()
    buf = PhaseAuditBuffer(run_id="run_ulid_test")
    buf.record("fabric", "fact_built", fact_id="f1")
    assert buf.persist(st) == 1


def test_start_execution_requires_plan(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep3")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep3"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "ETH-USDT",
                "side": "sell",
                "quantity": "0.1",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        for a in ("submit_for_confirm", "confirm"):
            client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": a},
                headers=h,
            )
        bad = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "start_execution"},
            headers=h,
        )
        assert bad.status_code == 400


def test_order_legs_after_start_execution(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep4")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep4"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "BTC-USDT",
                "side": "buy",
                "quantity": "0.01",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        for a in ("submit_for_confirm", "confirm", "mark_execution_planned"):
            rr = client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": a},
                headers=h,
            )
            assert rr.status_code == 200
        le = client.get(
            f"/v1/execution/intents/{iid}/order-legs", headers=h
        )
        assert le.status_code == 200
        assert le.json()["items"] == []

        sx = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "start_execution"},
            headers=h,
        )
        assert sx.status_code == 200
        assert sx.json()["item"]["state"] == "executing"

        le2 = client.get(
            f"/v1/execution/intents/{iid}/order-legs", headers=h
        )
        assert le2.status_code == 200
        items = le2.json()["items"]
        assert len(items) >= 1
        assert items[0]["leg_index"] >= 1
        assert items[0]["state"] == "created"
        assert items[0]["venue"] == "okx"

        fin = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "finish_execution"},
            headers=h,
        )
        assert fin.status_code == 200
        assert fin.json()["item"]["state"] == "finished"
        le3 = client.get(
            f"/v1/execution/intents/{iid}/order-legs", headers=h
        )
        for leg in le3.json()["items"]:
            assert leg["state"] == "filled"


def test_order_legs_canceled_on_abort_execution(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep5")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep5"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "binance",
                "symbol": "BTCUSDT",
                "side": "buy",
                "quantity": "0.01",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        for a in (
            "submit_for_confirm",
            "confirm",
            "mark_execution_planned",
            "start_execution",
        ):
            rr = client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": a},
                headers=h,
            )
            assert rr.status_code == 200
        ab = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "abort_execution"},
            headers=h,
        )
        assert ab.status_code == 200
        assert ab.json()["item"]["state"] == "canceled"
        legs = client.get(
            f"/v1/execution/intents/{iid}/order-legs", headers=h
        ).json()["items"]
        assert len(legs) >= 1
        for leg in legs:
            assert leg["state"] == "canceled"


def test_execution_outcome_404_until_terminal(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep7")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep7"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "BTC-USDT",
                "side": "buy",
                "quantity": "0.01",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        miss = client.get(f"/v1/execution/intents/{iid}/outcome", headers=h)
        assert miss.status_code == 404


def test_execution_outcome_after_finish(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep8")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep8"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "BTC-USDT",
                "side": "buy",
                "quantity": "0.01",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        for a in (
            "submit_for_confirm",
            "confirm",
            "mark_execution_planned",
            "start_execution",
            "finish_execution",
        ):
            rr = client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": a},
                headers=h,
            )
            assert rr.status_code == 200
        oc = client.get(f"/v1/execution/intents/{iid}/outcome", headers=h)
        assert oc.status_code == 200
        item = oc.json()["item"]
        assert item["intent_id"] == iid
        out = item["outcome"]
        assert out["schema"] == "execution_outcome_v1"
        assert out["terminal_action"] == "finish_execution"
        assert out["intent_state"] == "finished"
        assert out["post_trade_stub"]["leg_count"] >= 0
        stub = out["post_trade_stub"]
        if stub["leg_count"]:
            assert stub["fill_ratio"] == 1.0


def test_oms_dry_run_submit_sets_external_id(monkeypatch, pg_dsn):
    monkeypatch.setenv("SIGNALX_API_KEY", "ep6")
    monkeypatch.setenv("SIGNALX_OMS_LOG_DRY_RUN_SUBMIT", "1")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(pg_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ep6"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "okx",
                "symbol": "BTC-USDT",
                "side": "buy",
                "quantity": "0.02",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        for a in (
            "submit_for_confirm",
            "confirm",
            "mark_execution_planned",
            "start_execution",
        ):
            assert client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": a},
                headers=h,
            ).status_code == 200
        items = client.get(
            f"/v1/execution/intents/{iid}/order-legs", headers=h
        ).json()["items"]
        assert len(items) >= 1
        for leg in items:
            assert leg["state"] == "submitted"
            assert leg["external_order_id"]
            assert str(leg["external_order_id"]).startswith("dry-run:")
            assert leg["meta"].get("dry_run_adapter") is True
        fin = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "finish_execution"},
            headers=h,
        )
        assert fin.status_code == 200
        filled = client.get(
            f"/v1/execution/intents/{iid}/order-legs", headers=h
        ).json()["items"]
        for leg in filled:
            assert leg["state"] == "filled"
            assert leg["external_order_id"]
