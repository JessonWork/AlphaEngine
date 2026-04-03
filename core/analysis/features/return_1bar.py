"""单周期简单收益：与注册表 ``feat.return_1bar`` 对齐（依赖收盘价序列）。"""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence


@dataclass(frozen=True)
class Return1Bar:
    """最近一根 bar 相对前一收盘的涨跌比：c[-1]/c[-2]-1。"""

    ratio: float


def compute_return_1bar(closes: Sequence[float]) -> Return1Bar | None:
    """至少两根收盘价；否则 None。"""
    if len(closes) < 2:
        return None
    a, b = float(closes[-2]), float(closes[-1])
    if a == 0:
        return None
    return Return1Bar(ratio=b / a - 1.0)
