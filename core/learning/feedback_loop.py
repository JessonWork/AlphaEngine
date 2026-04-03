"""将一轮完整链路沉淀为学习样本（内存/日志；可接 Feature Store）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class LearningSample:
    fact_refs: list[str] = field(default_factory=list)
    signal_snapshot: dict[str, Any] = field(default_factory=dict)
    intent_snapshot: dict[str, Any] = field(default_factory=dict)
    risk_verdict: dict[str, Any] = field(default_factory=dict)
    execution_plan_id: str | None = None
    outcome: dict[str, Any] = field(default_factory=dict)


def record_closed_loop_sample(sample: LearningSample) -> dict[str, Any]:
    """返回可 JSON 序列化摘要；持久化由调用方决定。"""
    return {
        "fact_refs": list(sample.fact_refs),
        "signal": dict(sample.signal_snapshot),
        "intent": dict(sample.intent_snapshot),
        "risk": dict(sample.risk_verdict),
        "execution_plan_id": sample.execution_plan_id,
        "outcome": dict(sample.outcome),
    }
