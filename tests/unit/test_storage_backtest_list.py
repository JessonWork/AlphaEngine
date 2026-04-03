"""F-04：backtest_runs 列表。"""
from __future__ import annotations

import json

from core.intelligence.storage import Storage


def test_backtest_list_order_and_filter(tmp_path, postgres_dsn):
    db = tmp_path / "bl.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = json.dumps({"var": "a"})
    st.strategy_create(strategy_id="sx", version=1, entry_expr=ex, exit_expr=ex)
    r1 = st.backtest_insert(
        strategy_id="sx",
        strategy_version=1,
        feature_manifest_hash="0" * 16,
    )
    r2 = st.backtest_insert(
        strategy_id="sx",
        strategy_version=1,
        feature_manifest_hash="1" * 16,
    )
    all_rows = st.backtest_list(limit=10)
    assert len(all_rows) == 2
    assert int(all_rows[0]["id"]) == r2
    assert int(all_rows[1]["id"]) == r1
    one = st.backtest_list(strategy_id="sx", limit=1)
    assert len(one) == 1
    assert int(one[0]["id"]) == r2
