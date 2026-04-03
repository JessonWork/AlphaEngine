"""Execution OS canonical enumerations (PRD-aligned)."""
from __future__ import annotations

from enum import Enum


class SignalLifecycle(str, Enum):
    DETECTED = "detected"
    NORMALIZED = "normalized"
    SCORED = "scored"
    FUSED = "fused"
    EXPIRED = "expired"
    PROMOTED = "promoted"


class IntentState(str, Enum):
    DRAFT = "draft"
    RISK_REVIEW = "risk_review"
    APPROVED = "approved"
    EXECUTION_PLANNED = "execution_planned"
    EXECUTING = "executing"
    FINISHED = "finished"
    REJECTED = "rejected"
    CANCELED = "canceled"


class RiskDecision(str, Enum):
    APPROVE = "approve"
    AMEND = "amend"
    REJECT = "reject"


class OrderLifecycle(str, Enum):
    CREATED = "created"
    SUBMITTED = "submitted"
    ACKNOWLEDGED = "acknowledged"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELED = "canceled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class StrategyLifecycle(str, Enum):
    CREATED = "created"
    ACTIVE = "active"
    ADJUSTED = "adjusted"
    EXITED = "exited"
    SUSPENDED = "suspended"
    STOPPED_BY_RISK = "stopped_by_risk"
    EXPIRED = "expired"
