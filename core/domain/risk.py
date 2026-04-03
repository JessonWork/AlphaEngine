"""Risk verdict (Risk Layer): approve / amend / reject."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .enums import RiskDecision


@dataclass(frozen=True)
class RiskVerdict:
    decision: RiskDecision
    approved: bool
    adjustments: dict[str, Any] = field(default_factory=dict)
    reasons: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def approve(cls, *, reasons: tuple[str, ...] = ()) -> RiskVerdict:
        return cls(
            decision=RiskDecision.APPROVE,
            approved=True,
            adjustments={},
            reasons=reasons,
        )

    @classmethod
    def amend(
        cls,
        adjustments: dict[str, Any],
        *,
        reasons: tuple[str, ...] = (),
    ) -> RiskVerdict:
        return cls(
            decision=RiskDecision.AMEND,
            approved=True,
            adjustments=dict(adjustments),
            reasons=reasons,
        )

    @classmethod
    def reject(cls, *, reasons: tuple[str, ...]) -> RiskVerdict:
        return cls(
            decision=RiskDecision.REJECT,
            approved=False,
            adjustments={},
            reasons=reasons,
        )
