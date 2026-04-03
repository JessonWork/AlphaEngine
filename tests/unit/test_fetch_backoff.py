"""抓取失败退避（SIGNALX_FETCH_BACKOFF）。"""
from __future__ import annotations

import json

from core.intelligence.storage import Storage


def test_fetch_backoff_skip_until_expired(tmp_path, monkeypatch, postgres_dsn):
    monkeypatch.delenv("SIGNALX_FETCH_BACKOFF", raising=False)
    db = tmp_path / "bo.db"
    st = Storage(postgres_dsn)
    st.init_db()
    st.record_fetch_health("Binance", ok=False, error="down")
    skip, why = st.fetch_should_skip_backoff("Binance")
    assert skip is True
    assert why and "backoff_until" in why

    h = st.get_source_health()
    h["Binance"]["backoff_until"] = "2000-01-01T00:00:00Z"
    st.set_bot_meta("source_health", json.dumps(h))
    assert st.fetch_should_skip_backoff("Binance")[0] is False


def test_fetch_backoff_disabled(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("SIGNALX_FETCH_BACKOFF", "0")
    db = tmp_path / "bod.db"
    st = Storage(postgres_dsn)
    st.init_db()
    st.record_fetch_health("OKX", ok=False, error="x")
    h = st.get_source_health()["OKX"]
    assert "backoff_until" not in h
    assert st.fetch_should_skip_backoff("OKX")[0] is False


def test_fetch_backoff_success_clears(tmp_path, monkeypatch, postgres_dsn):
    monkeypatch.delenv("SIGNALX_FETCH_BACKOFF", raising=False)
    db = tmp_path / "bok.db"
    st = Storage(postgres_dsn)
    st.init_db()
    st.record_fetch_health("Bybit", ok=False, error="a")
    st.record_fetch_health("Bybit", ok=True, items_fetched=1, new_saved=0)
    ent = st.get_source_health()["Bybit"]
    assert ent.get("consecutive_failures") == 0
    assert "backoff_until" not in ent
