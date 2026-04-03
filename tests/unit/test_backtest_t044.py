"""T-044: 回测内核 happy path / 边界（含 OKX 路径 mock）。"""
from __future__ import annotations

import json

import pytest

from core.analysis.backtest import run_backtest_placeholder, synthetic_backtest_metrics
from core.analysis.backtest import placeholder_kernel as pk


def _fake_candles_uptrend():
    return [
        ["1000", "1", "1", "1", "100.0", "0", "0", "0", "1"],
        ["2000", "1", "1", "1", "110.0", "0", "0", "0", "1"],
        ["3000", "1", "1", "1", "121.0", "0", "0", "0", "1"],
    ]


@pytest.fixture
def storage_with_strategy(storage):
    st = storage
    ex = json.dumps({"==": [1, 1]})
    st.strategy_create(
        strategy_id="s_okx",
        version=1,
        entry_expr=ex,
        exit_expr=json.dumps({"==": [1, 0]}),
    )
    return st


def test_okx_kernel_path_uses_strategy_sim(monkeypatch, storage_with_strategy):
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "1")
    monkeypatch.setattr(pk, "okx_fetch_candles_sync", lambda **kwargs: _fake_candles_uptrend())
    st = storage_with_strategy
    rid = st.backtest_insert(
        strategy_id="s_okx",
        strategy_version=1,
        feature_manifest_hash="0" * 16,
    )
    run_backtest_placeholder(st, rid)
    row = st.backtest_get_by_id(rid)
    assert row["status"] == "succeeded"
    m = json.loads(row["metrics_json"])
    assert m["kernel"] == "okx_strategy_v1"
    assert m.get("inst_id")
    assert m["roi"] != 0.0 or m["n_periods"] >= 1


def test_okx_failure_falls_back_to_synthetic(monkeypatch, storage_with_strategy):
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "1")

    def boom(**kwargs):
        raise RuntimeError("network")

    monkeypatch.setattr(pk, "okx_fetch_candles_sync", boom)
    st = storage_with_strategy
    rid = st.backtest_insert(
        strategy_id="s_okx",
        strategy_version=1,
        feature_manifest_hash="f" * 16,
    )
    run_backtest_placeholder(st, rid)
    row = st.backtest_get_by_id(rid)
    assert row["status"] == "succeeded"
    m = json.loads(row["metrics_json"])
    assert m["kernel"] == "placeholder_synthetic_v1"


def test_synthetic_n_periods_clamped():
    lo = synthetic_backtest_metrics(
        strategy_id="x",
        strategy_version=1,
        feature_manifest_hash="a" * 16,
        n_periods=3,
    )
    hi = synthetic_backtest_metrics(
        strategy_id="x",
        strategy_version=1,
        feature_manifest_hash="a" * 16,
        n_periods=9000,
    )
    assert lo["n_periods"] == 10
    assert hi["n_periods"] == 512
