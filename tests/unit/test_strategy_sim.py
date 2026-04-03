"""K 线 × 策略 DSL 模拟。"""
import pytest

from core.analysis.backtest.strategy_sim import (
    period_returns_from_equity,
    simulate_long_only_on_closes,
)


def test_flat_when_never_enter():
    closes = [10.0, 11.0, 12.0]
    entry = {"==": [1, 0]}
    exit_r = {"==": [1, 1]}
    eq, tr = simulate_long_only_on_closes(closes, entry, exit_r)
    assert eq[0] == 1.0 and eq[-1] == 1.0
    assert tr == 0


def test_always_long_uptrend_makes_profit():
    closes = [10.0, 11.0, 12.1]
    entry = {"==": [1, 1]}
    exit_r = {"==": [1, 0]}
    eq, tr = simulate_long_only_on_closes(closes, entry, exit_r)
    assert eq[-1] > 1.0
    assert tr >= 1
    rets = period_returns_from_equity(eq)
    assert len(rets) == len(eq) - 1


def test_need_at_least_two_closes():
    with pytest.raises(ValueError, match="at least 2"):
        simulate_long_only_on_closes([1.0], {"==": [1, 1]}, {"==": [1, 0]})


def test_period_returns_empty_for_short_equity():
    assert period_returns_from_equity([]) == []
    assert period_returns_from_equity([1.0]) == []


def test_invalid_rule_eval_treated_as_false():
    """eval_rule 抛错时 safe_bool 为假，不因 DSL 错误崩模拟。"""
    closes = [10.0, 10.0, 10.0]
    bad = {"unknown_op": [1]}
    eq, tr = simulate_long_only_on_closes(closes, bad, bad)
    assert eq[0] == 1.0 and eq[-1] == 1.0
    assert tr == 0


def test_exit_flatlines_after():
    closes = [100.0, 110.0, 120.0, 130.0]
    # i=1 enter; i=2 exit (in_pos True at start of i=2, ret applied, then exit)
    entry = {"==": [{"var": "bar.i"}, 1]}
    exit_r = {"==": [{"var": "bar.i"}, 2]}
    eq, tr = simulate_long_only_on_closes(closes, entry, exit_r)
    assert tr >= 2
    # 出场后净值不应再随涨价变化
    final_before_last = eq[-2]
    assert abs(eq[-1] - final_before_last) < 1e-9
