"""策略 DSL × 收盘价序列：逐 K 线减仓/加仓（仅做多、全仓）模拟。"""
from __future__ import annotations

from typing import Any

from ..strategies.jsonlogic_sandbox import StrategyExprError, eval_rule


def simulate_long_only_on_closes(
    closes: list[float],
    entry_rule: Any,
    exit_rule: Any,
) -> tuple[list[float], int]:
    """
    在每根 K 线收盘时评估 `exit_rule` / `entry_rule`。

    - 已持仓：先按本根涨跌幅 **计入净值**，再判断是否 `exit`。
    - 空仓：判断是否 `entry`；当根入场则从下根起享受涨跌。

    求值上下文（`var` 路径）::

        bar.close, bar.prev_close, bar.ret, bar.i
        position.is_open  # 本段开始时的持仓状态（计价前）

    返回 (equity 曲线, 状态切换次数)。
    """
    if len(closes) < 2:
        raise ValueError("need at least 2 closes")
    equity: list[float] = [1.0]
    in_pos = False
    transitions = 0

    def safe_bool(rule: Any, ctx: dict[str, Any]) -> bool:
        try:
            return bool(eval_rule(rule, ctx))
        except StrategyExprError:
            return False

    for i in range(1, len(closes)):
        prev_c = closes[i - 1]
        c = closes[i]
        ret = 0.0 if prev_c == 0 else c / prev_c - 1.0
        eq = equity[-1]
        if in_pos:
            eq *= 1.0 + ret
        ctx = {
            "bar": {
                "close": c,
                "prev_close": prev_c,
                "ret": ret,
                "i": i,
            },
            "position": {"is_open": in_pos},
        }
        if in_pos and safe_bool(exit_rule, ctx):
            in_pos = False
            transitions += 1
        ctx_after_exit = {
            "bar": {
                "close": c,
                "prev_close": prev_c,
                "ret": ret,
                "i": i,
            },
            "position": {"is_open": in_pos},
        }
        if not in_pos and safe_bool(entry_rule, ctx_after_exit):
            in_pos = True
            transitions += 1
        equity.append(eq)
    return equity, transitions


def period_returns_from_equity(equity: list[float]) -> list[float]:
    """相邻净值比 → 周期收益（用于 Sharpe / win_rate 等）。"""
    if len(equity) < 2:
        return []
    out: list[float] = []
    for j in range(1, len(equity)):
        a, b = equity[j - 1], equity[j]
        out.append(0.0 if a == 0 else b / a - 1.0)
    return out
