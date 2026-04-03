"""T-052：Agent 工具逻辑单测（不经过 HTTP）。"""
from __future__ import annotations

import json

from core.api.platform_agent_tools import (
    _tool_list_feature_definitions,
    _tool_search_signals,
    _tool_submit_backtest,
)
from core.api.v1_envelope import API_SCHEMA_VERSION
from core.intelligence.storage import Storage
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier


def test_tool_search_signals_returns_v1_envelope(tmp_path, postgres_dsn):
    db = tmp_path / "t052.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    st.save_scored_signal(
        ScoredSignal(
            token_address="0x1",
            chain="ETH",
            symbol="T",
            chain_signal=ChainSignal(
                token_address="0x1", chain="ETH", symbol="T"
            ),
            tier=SignalTier.A,
            total_score=1.0,
            chain_score=1.0,
            x_score=0.0,
            exchange_score=0.0,
            dex_url=None,
            scored_at="2026-04-01T00:00:00Z",
        )
    )
    out = _tool_search_signals(st, {"limit": 5, "feed": "chain", "chain": "eth"})
    assert out["schema_version"] == API_SCHEMA_VERSION
    assert len(out["items"]) == 1
    assert out["items"][0]["feed"] == "chain"


def test_tool_list_feature_definitions_envelope():
    out = _tool_list_feature_definitions({})
    assert out["schema_version"] == API_SCHEMA_VERSION
    assert out["count"] == len(out["items"]) == 2
    assert len(out["feature_manifest_hash"]) == 64


def test_tool_submit_backtest_runs_kernel(monkeypatch, tmp_path, postgres_dsn):
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "0")
    db = tmp_path / "t052bt.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = json.dumps({"var": "z"})
    st.strategy_create(strategy_id="sbt", version=1, entry_expr=ex, exit_expr=ex)
    out = _tool_submit_backtest(
        st,
        {
            "strategy_id": "sbt",
            "strategy_version": 1,
            "feature_manifest_hash": "0" * 16,
        },
    )
    assert out["schema_version"] == API_SCHEMA_VERSION
    assert out["item"]["status"] == "succeeded"
    assert out["item"]["metrics"]["kernel"] == "placeholder_synthetic_v1"
    assert out["item"]["metrics"].get("feature_manifest_matches_builtin") is False
