"""Execution plan (Execution Planning layer)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RouteSlice:
    venue: str
    allocation_pct: float


@dataclass(frozen=True)
class ChildOrderSpec:
    sequence: int
    type: str
    size: float
    price: float | None = None


@dataclass
class ExecutionPlan:
    execution_plan_id: str
    parent_intent_id: str
    execution_style: str
    routes: list[RouteSlice] = field(default_factory=list)
    child_orders: list[ChildOrderSpec] = field(default_factory=list)
    fallback: dict[str, Any] = field(default_factory=dict)
