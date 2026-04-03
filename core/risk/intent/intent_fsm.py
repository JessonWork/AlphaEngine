"""ExecutionIntent 状态机：与 Execution OS 设计对齐，可审计半自动流。"""
from __future__ import annotations

# 历史状态别名 → 规范化状态（DB 迁移亦会重写）
_LEGACY_TO_CANONICAL: dict[str, str] = {
    "pending_confirm": "risk_review",
    "confirmed": "approved",
    "cancelled": "canceled",
}


def normalize_intent_state(state: str | None) -> str:
    s = (state or "").strip().lower()
    return _LEGACY_TO_CANONICAL.get(s, s)


INTENT_STATES = frozenset(
    {
        "draft",
        "risk_review",
        "approved",
        "execution_planned",
        "executing",
        "finished",
        "rejected",
        "canceled",
    }
)

# (规范化当前状态, 动作) -> 新状态
_TRANSITIONS: dict[tuple[str, str], str] = {
    ("draft", "submit_for_confirm"): "risk_review",
    ("risk_review", "confirm"): "approved",
    ("risk_review", "cancel"): "canceled",
    ("risk_review", "reject"): "rejected",
    ("approved", "mark_execution_planned"): "execution_planned",
    ("execution_planned", "start_execution"): "executing",
    ("executing", "finish_execution"): "finished",
    ("executing", "abort_execution"): "canceled",
}


def resolve_transition(current_state: str, action: str) -> str:
    cur = normalize_intent_state(current_state)
    act = (action or "").strip().lower()
    key = (cur, act)
    if key not in _TRANSITIONS:
        raise ValueError(
            f"invalid intent transition: state={cur!r} action={act!r}"
        )
    return _TRANSITIONS[key]


def intent_terminal_state(state: str) -> bool:
    s = normalize_intent_state(state)
    return s in ("finished", "rejected", "canceled")
