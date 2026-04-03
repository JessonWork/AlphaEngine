"""事后粗粒度归因与执行质量摘要（供学习层与报告使用）。"""
from __future__ import annotations

from typing import Any


def summarize_execution_quality(
    *,
    fill_ratio: float,
    slippage_bps: float | None,
    latency_ms: float | None,
) -> dict[str, Any]:
    return {
        "fill_ratio": fill_ratio,
        "slippage_bps": slippage_bps,
        "latency_ms": latency_ms,
        "quality_tag": "ok"
        if fill_ratio >= 0.9
        else ("degraded" if fill_ratio >= 0.4 else "poor"),
    }


def attribut_bucket(
    *,
    signal_correct: bool | None,
    strategy_fit: bool | None,
    execution_drag: bool | None,
    risk_saved: bool | None,
) -> str:
    if execution_drag:
        return "execution_drag"
    if risk_saved:
        return "risk_mitigation"
    if signal_correct is False:
        return "signal_error"
    if strategy_fit is False:
        return "strategy_mismatch"
    return "unknown_or_mixed"
