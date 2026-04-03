"""T-041/T-042: BacktestRun 存储 + feature_manifest_hash + 占位内核。"""
from __future__ import annotations

import json

import pytest

from core.intelligence.storage import Storage
from core.analysis.features.registry import builtin_feature_registry_dict
from core.analysis.backtest import (
    backtest_row_to_api_item,
    run_backtest_placeholder,
    synthetic_backtest_metrics,
)


@pytest.fixture(autouse=True)
def _no_okx_in_backtest_tests(monkeypatch):
    """CI/单测不拉 OKX，由合成内核保证确定性。"""
    monkeypatch.setenv("SIGNALX_BACKTEST_USE_OKX", "0")


def test_synthetic_metrics_deterministic():
    m1 = synthetic_backtest_metrics(
        strategy_id="a",
        strategy_version=1,
        feature_manifest_hash="deadbeefcafe",
    )
    m2 = synthetic_backtest_metrics(
        strategy_id="a",
        strategy_version=1,
        feature_manifest_hash="deadbeefcafe",
    )
    assert m1 == m2
    assert m1["kernel"] == "placeholder_synthetic_v1"
    assert "roi" in m1 and "sharpe" in m1 and "max_drawdown" in m1
    assert "win_rate" in m1
    assert m1.get("feature_manifest_matches_builtin") is False
    assert m1.get("feature_manifest_builtin_hash") == builtin_feature_registry_dict()[
        "feature_manifest_hash"
    ]


def test_synthetic_metrics_builtin_hash_matches():
    h = builtin_feature_registry_dict()["feature_manifest_hash"]
    m = synthetic_backtest_metrics(
        strategy_id="x",
        strategy_version=1,
        feature_manifest_hash=h,
    )
    assert m["feature_manifest_matches_builtin"] is True
    assert m["feature_manifest_builtin_hash"] == h


def test_backtest_storage_and_runner(tmp_path, postgres_dsn):
    db = tmp_path / "bt.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = json.dumps({"var": "x"})
    st.strategy_create(
        strategy_id="s1",
        version=1,
        entry_expr=ex,
        exit_expr=ex,
    )
    h = "a" * 16
    rid = st.backtest_insert(
        strategy_id="s1",
        strategy_version=1,
        feature_manifest_hash=h,
    )
    assert rid >= 1
    run_backtest_placeholder(st, rid)
    row = st.backtest_get_by_id(rid)
    assert row is not None
    assert row["status"] == "succeeded"
    assert row["metrics_json"]
    m = json.loads(row["metrics_json"])
    assert m["kernel"] == "placeholder_synthetic_v1"

    api_item = backtest_row_to_api_item(row)
    assert api_item["feature_manifest_hash"] == h
    assert api_item["metrics"] == m


def test_backtest_runner_missing_strategy(tmp_path, postgres_dsn):
    db = tmp_path / "bt2.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    rid = st.backtest_insert(
        strategy_id="ghost",
        strategy_version=9,
        feature_manifest_hash="abcd1234efgh5678",
    )
    run_backtest_placeholder(st, rid)
    row = st.backtest_get_by_id(rid)
    assert row["status"] == "failed"
    assert "not found" in (row["error_message"] or "")


def test_backtest_insert_rejects_short_hash(tmp_path, postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_signals_db()
    with pytest.raises(ValueError, match="8"):
        st.backtest_insert(
            strategy_id="a",
            strategy_version=1,
            feature_manifest_hash="short",
        )
