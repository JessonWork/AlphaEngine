"""T-060：INTENT HTTP + Storage + 守卫。"""
from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from core.api.api_server import create_app
from core.intelligence.storage import Storage
from core.execution import intent_allows_live_submit


@pytest.fixture(autouse=True)
def _clear_api_rate_limit_env(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE", raising=False)
    monkeypatch.delenv("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", raising=False)
    monkeypatch.delenv("SIGNALX_AGENT_DAILY_LIMIT_PER_KEY", raising=False)


def test_intent_api_flow(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ex.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ex")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ex"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u1",
                "exchange": "okx",
                "symbol": "BTC-USDT",
                "side": "buy",
                "quantity": "0.001",
                "risk_checks_passed": ["tier_ok"],
            },
            headers=h,
        )
        assert r.status_code == 200
        item = r.json()["item"]
        assert item["state"] == "draft"
        iid = item["intent_id"]

        r2 = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "submit_for_confirm"},
            headers=h,
        )
        assert r2.status_code == 200
        assert r2.json()["item"]["state"] == "risk_review"

        r3 = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "confirm"},
            headers=h,
        )
        assert r3.status_code == 200
        assert r3.json()["item"]["state"] == "approved"
        assert r3.json()["item"]["confirmed_at"]

        g = client.get(f"/v1/execution/intents/{iid}", headers=h)
        assert g.status_code == 200
        assert g.json()["item"]["risk_checks_passed"] == ["tier_ok"]
        assert g.json()["item"].get("dry_run_submit") in (None, {})

        lst = client.get("/v1/execution/intents?user_id=u1&limit=10", headers=h)
        assert lst.status_code == 200
        body = lst.json()
        assert "items" in body
        assert isinstance(body["items"], list)
        assert any(it.get("intent_id") == iid for it in body["items"])


def test_intent_invalid_transition_400(monkeypatch, tmp_path, postgres_dsn):
    db = tmp_path / "ex2.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ex2")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()
    with TestClient(create_app()) as client:
        h = {"Authorization": "Bearer ex2"}
        r = client.post(
            "/v1/execution/intents",
            json={
                "user_id": "u",
                "exchange": "x",
                "symbol": "S",
                "side": "sell",
                "quantity": "1",
            },
            headers=h,
        )
        iid = r.json()["item"]["intent_id"]
        bad = client.post(
            f"/v1/execution/intents/{iid}/transition",
            json={"action": "confirm"},
            headers=h,
        )
        assert bad.status_code == 400


def test_intent_guard_blocks_live_without_policy(monkeypatch):
    monkeypatch.delenv("SIGNALX_EXECUTION_MODE", raising=False)
    row = {"state": "approved"}
    assert intent_allows_live_submit(row) is False


def test_intent_confirm_logs_dry_run_when_env(monkeypatch, tmp_path, caplog, postgres_dsn):
    monkeypatch.setenv("SIGNALX_INTENT_LOG_DRY_RUN_SUBMIT", "1")
    db = tmp_path / "ex3.db"
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("SIGNALX_API_KEY", "ex3")
    monkeypatch.delenv("SIGNALX_API_DOCS", raising=False)
    Storage(postgres_dsn).init_signals_db()

    with caplog.at_level(logging.INFO, logger="core.api.api_server"):
        with TestClient(create_app()) as client:
            h = {"Authorization": "Bearer ex3"}
            r = client.post(
                "/v1/execution/intents",
                json={
                    "user_id": "u1",
                    "exchange": "okx",
                    "symbol": "BTC-USDT",
                    "side": "buy",
                    "quantity": "0.01",
                    "risk_checks_passed": [],
                },
                headers=h,
            )
            iid = r.json()["item"]["intent_id"]
            client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": "submit_for_confirm"},
                headers=h,
            )
            r_c = client.post(
                f"/v1/execution/intents/{iid}/transition",
                json={"action": "confirm"},
                headers=h,
            )
            assert r_c.status_code == 200
            sub = r_c.json()["item"]["dry_run_submit"]
            assert sub is not None
            assert sub["ok"] is True
            assert str(sub["order_id"]).startswith("dry-run:")
            g = client.get(f"/v1/execution/intents/{iid}", headers=h)
            assert g.json()["item"]["dry_run_submit"]["order_id"] == sub["order_id"]

    assert any(
        "execution.intent.dry_run_submit" in rec.message for rec in caplog.records
    )
    assert any("dry-run:" in rec.message for rec in caplog.records)
