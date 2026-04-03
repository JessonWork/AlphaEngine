"""Decision context + strategy intent spec (Decision layer)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DecisionContext:
    """用户/账户/市场/系统上下文装配结果。"""

    opportunity_ref: str
    user_profile: dict[str, Any] = field(default_factory=dict)
    account_snapshot: dict[str, Any] = field(default_factory=dict)
    market_regime: dict[str, Any] = field(default_factory=dict)
    system_health: dict[str, Any] = field(default_factory=dict)


@dataclass
class StrategyIntentSpec:
    """策略意图（非 DB execution_intents 行，而是规划层语义对象）。"""

    intent_id: str
    strategy_type: str
    action: str
    symbol: str
    position_sizing: dict[str, Any] = field(default_factory=dict)
    entry: dict[str, Any] = field(default_factory=dict)
    exit_: dict[str, Any] = field(default_factory=dict)
    constraints: dict[str, Any] = field(default_factory=dict)
    explanation: list[str] = field(default_factory=list)
