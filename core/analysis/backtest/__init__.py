"""回测：OKX K 线 + 策略 DSL 模拟；离线合成兜底。"""
from .placeholder_kernel import (
    backtest_row_to_api_item,
    run_backtest_placeholder,
    synthetic_backtest_metrics,
)
from .strategy_sim import (
    period_returns_from_equity,
    simulate_long_only_on_closes,
)

__all__ = [
    "backtest_row_to_api_item",
    "period_returns_from_equity",
    "run_backtest_placeholder",
    "simulate_long_only_on_closes",
    "synthetic_backtest_metrics",
]
