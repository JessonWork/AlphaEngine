"""订单生命周期状态机（设计文档 Order 状态）。"""
from __future__ import annotations

ORDER_STATES = frozenset(
    {
        "created",
        "submitted",
        "acknowledged",
        "partially_filled",
        "filled",
        "canceled",
        "rejected",
        "expired",
    }
)

_TRANSITIONS: dict[tuple[str, str], str] = {
    ("created", "submit"): "submitted",
    ("submitted", "ack"): "acknowledged",
    ("acknowledged", "partial"): "partially_filled",
    ("partially_filled", "partial"): "partially_filled",
    ("partially_filled", "fill"): "filled",
    ("acknowledged", "fill"): "filled",
    ("acknowledged", "cancel"): "canceled",
    ("partially_filled", "cancel"): "canceled",
    ("acknowledged", "reject"): "rejected",
    ("submitted", "reject"): "rejected",
    ("acknowledged", "expire"): "expired",
}


def resolve_order_transition(current_state: str, action: str) -> str:
    cur = (current_state or "").strip().lower()
    act = (action or "").strip().lower()
    key = (cur, act)
    if key not in _TRANSITIONS:
        raise ValueError(
            f"invalid order transition: state={cur!r} action={act!r}"
        )
    return _TRANSITIONS[key]


def order_terminal_state(state: str) -> bool:
    return (state or "").strip().lower() in (
        "filled",
        "canceled",
        "rejected",
        "expired",
    )
