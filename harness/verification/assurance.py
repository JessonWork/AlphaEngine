"""Assurance 留痕类型常量（ARCHITECTURE.md §11 H-2）。"""
from __future__ import annotations

# 与验证记录类型 Replay | Simulation | Risk Check 对齐（工程值小写+下划线）
HARNESS_TRACE_KINDS: frozenset[str] = frozenset(
    {"replay", "simulation", "risk_check"}
)


def normalize_harness_trace_kind(raw: str) -> str:
    """返回小写规范 kind；非法则抛出 ValueError（供 Storage.harness_trace_insert 等复用）。"""
    kind = (raw or "").strip().lower()
    if kind not in HARNESS_TRACE_KINDS:
        raise ValueError(
            "trace_kind must be one of "
            + ", ".join(sorted(HARNESS_TRACE_KINDS))
        )
    return kind


# `payload` 建议键与归并逻辑见 `replay_payload.py`（盒 3 · Replay/Simulation 规范）。
