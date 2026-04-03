"""Web read-only console (server-side API proxy)."""
import pytest
from fastapi.testclient import TestClient

import core.api.web_console as web_console
from core.api.web_console import create_web_app, pick_backend_api_key


def test_pick_backend_api_key_prefers_single(monkeypatch):
    monkeypatch.setenv("SIGNALX_API_KEY", "a")
    monkeypatch.setenv("SIGNALX_API_KEYS", "b,c")
    assert pick_backend_api_key() == "a"


def test_pick_backend_api_key_fallback_list(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.setenv("SIGNALX_API_KEYS", " x , y ")
    assert pick_backend_api_key() == "x"


def test_pick_backend_api_key_empty(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_KEYS", raising=False)
    assert pick_backend_api_key() is None


@pytest.fixture
def web_client(monkeypatch):
    monkeypatch.delenv("SIGNALX_API_KEY", raising=False)
    monkeypatch.delenv("SIGNALX_API_KEYS", raising=False)
    app = create_web_app()
    with TestClient(app) as client:
        yield client


def test_overview_returns_html(web_client):
    r = web_client.get("/")
    assert r.status_code == 200
    assert "AlphaEngine" in r.text


def test_scored_requires_api_key(web_client):
    r = web_client.get("/scored")
    assert r.status_code == 503


def test_announcements_requires_api_key(web_client):
    r = web_client.get("/announcements")
    assert r.status_code == 503


def test_engine_requires_api_key(web_client):
    r = web_client.get("/engine")
    assert r.status_code == 503


def test_engine_list_uses_fetch_backend(monkeypatch):
    monkeypatch.setenv("SIGNALX_API_KEY", "k")

    async def fake_fetch(_client, path, *, params=None, with_auth=True):
        assert path == "/v1/engine_signals"
        return 200, {
            "schema_version": 1,
            "items": [
                {
                    "id": 12,
                    "kind": "FUSED_LISTING_ONCHAIN",
                    "severity_tier": "S",
                    "score": 88.0,
                    "merge_key": "FUSED_LISTING_ONCHAIN|PEPE",
                    "created_at": "2026-03-20",
                }
            ],
        }

    monkeypatch.setattr(web_console, "fetch_backend", fake_fetch)
    with TestClient(create_web_app()) as client:
        r = client.get("/engine")
    assert r.status_code == 200
    assert "FUSED_LISTING_ONCHAIN" in r.text
    assert "/engine/12" in r.text


def test_engine_detail_not_found(monkeypatch):
    monkeypatch.setenv("SIGNALX_API_KEY", "k")

    async def fake_fetch(_client, path, *, params=None, with_auth=True):
        assert path == "/v1/engine_signals"
        assert params.get("engine_signal_id") == 42
        return 404, {}

    monkeypatch.setattr(web_console, "fetch_backend", fake_fetch)
    with TestClient(create_web_app()) as client:
        r = client.get("/engine/42")
    assert r.status_code == 404
    assert "无此引擎" in r.text


def test_scored_list_uses_fetch_backend(monkeypatch):
    monkeypatch.setenv("SIGNALX_API_KEY", "k")

    async def fake_fetch(_client, path, *, params=None, with_auth=True):
        assert path == "/v1/scored_signals"
        return 200, {
            "schema_version": 1,
            "items": [
                {
                    "id": 7,
                    "symbol": "ABC",
                    "chain": "ETH",
                    "token_address": "0xabc",
                    "tier": "A",
                    "total_score": 55.0,
                    "scored_at": "2026-01-01",
                }
            ],
        }

    monkeypatch.setattr(web_console, "fetch_backend", fake_fetch)
    with TestClient(create_web_app()) as client:
        r = client.get("/scored")
    assert r.status_code == 200
    assert "ABC" in r.text
    assert "/scored/7" in r.text


def test_scored_detail_not_found(monkeypatch):
    monkeypatch.setenv("SIGNALX_API_KEY", "k")

    async def fake_fetch(_client, path, *, params=None, with_auth=True):
        assert path == "/v1/scored_signals"
        assert params.get("scored_signal_id") == 99
        return 404, {"schema_version": 1, "error": {}}

    monkeypatch.setattr(web_console, "fetch_backend", fake_fetch)
    with TestClient(create_web_app()) as client:
        r = client.get("/scored/99")
    assert r.status_code == 404
    assert "无此快照" in r.text
