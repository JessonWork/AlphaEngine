"""T-040: Strategy 存储 + JSON 沙箱表达式。"""
from __future__ import annotations

import json

import pytest
from psycopg.errors import UniqueViolation

from core.intelligence.storage import Storage
from core.analysis.strategies import StrategyExprError, eval_rule, validate_rule


def test_jsonlogic_validate_rejects_unknown_op():
    with pytest.raises(StrategyExprError, match="not allowed"):
        validate_rule({"evil": [1, 2]})


def test_jsonlogic_eval_tier_and_score():
    entry = {
        "and": [
            {"==": [{"var": "signal.tier"}, "A"]},
            {">=": [{"var": "signal.total_score"}, 50]},
        ]
    }
    data = {"signal": {"tier": "A", "total_score": 60}}
    assert eval_rule(entry, data) is True
    assert eval_rule(entry, {"signal": {"tier": "B", "total_score": 60}}) is False


def test_jsonlogic_if_cat():
    rule = {"if": [{"var": "x"}, {"cat": ["a", {"var": "y"}]}, "none"]}
    assert eval_rule(rule, {"x": True, "y": "b"}) == "ab"
    assert eval_rule(rule, {"x": False, "y": "b"}) == "none"


def test_storage_strategy_roundtrip_and_reject_bad_expr(tmp_path, postgres_dsn):
    db = tmp_path / "s.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    entry = json.dumps({"==": [{"var": "signal.tier"}, "S"]})
    exit_ = json.dumps({"==": [{"var": "signal.tier"}, "C"]})
    rid = st.strategy_create(
        strategy_id="s-demo",
        version=1,
        status="draft",
        entry_expr=entry,
        exit_expr=exit_,
        position_size="0.25",
        owner_user_id="u1",
    )
    assert rid >= 1
    row = st.strategy_get(strategy_id="s-demo", version=1)
    assert row is not None
    assert row["status"] == "draft"
    assert row["position_size"] == "0.25"
    assert json.loads(row["entry_expr"]) == json.loads(entry)

    with pytest.raises(ValueError, match="not allowed|operator"):
        st.strategy_create(
            strategy_id="bad",
            entry_expr=json.dumps({"hack": True}),
            exit_expr=json.dumps({"var": "x"}),
        )

    with pytest.raises(ValueError, match="position_size"):
        st.strategy_create(
            strategy_id="bad2",
            entry_expr=json.dumps({"var": "a"}),
            exit_expr=json.dumps({"var": "a"}),
            position_size="-1",
        )

    rows = st.strategy_list(owner_user_id="u1")
    assert len(rows) == 1
    assert rows[0]["strategy_id"] == "s-demo"


def test_storage_strategy_unique_version(tmp_path, postgres_dsn):
    db = tmp_path / "u.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ex = json.dumps({"var": "a"})
    st.strategy_create(strategy_id="dup", version=1, entry_expr=ex, exit_expr=ex)
    with pytest.raises(UniqueViolation):
        st.strategy_create(
            strategy_id="dup", version=1, entry_expr=ex, exit_expr=ex
        )
