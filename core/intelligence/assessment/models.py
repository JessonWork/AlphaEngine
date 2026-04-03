"""情报评估逻辑模型（002）；持久化见 ``Storage.save_intelligence_assessment``。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .agreement import SourceAgreement


@dataclass
class IntelligenceAssessment:
    """写入前/读取后的情报行；``assessment_id`` 仅落库后有值。"""

    subject_type: str
    subject_key: str
    assessment_kind: str
    source_agreement: SourceAgreement | str
    confidence: float
    fact_refs: tuple[str, ...]
    payload: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1
    valid_until: str | None = None
    public_assessment_id: str | None = None
    assessment_id: int | None = None

    def source_agreement_value(self) -> str:
        sa = self.source_agreement
        return sa.value if isinstance(sa, SourceAgreement) else str(sa)


@dataclass(frozen=True)
class IntelligenceAssessmentUpsertResult:
    assessment_id: int
    inserted: bool
