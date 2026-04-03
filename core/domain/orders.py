"""Parent/child order tracking (Execution layer semantics)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .enums import OrderLifecycle


@dataclass
class OrderStateSnapshot:
    order_id: str
    parent_order_id: str | None
    state: OrderLifecycle
    venue: str
    meta: dict[str, Any] = field(default_factory=dict)
