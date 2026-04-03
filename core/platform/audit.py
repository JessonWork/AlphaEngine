"""Lightweight in-memory phase audit buffer (可对接持久化 Audit Log)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from ..domain import AuditStep

if TYPE_CHECKING:
    from ..intelligence.storage import Storage


@dataclass
class PhaseAuditBuffer:
    run_id: str
    steps: list[AuditStep] = field(default_factory=list)

    def record(self, phase: str, detail: str, **refs: object) -> None:
        ts = datetime.now(timezone.utc)
        self.steps.append(
            AuditStep(phase=phase, detail=detail, ts=ts, refs=dict(refs))
        )

    def persist(self, storage: "Storage") -> int:
        """将缓冲写入 ``os_audit_events``；返回插入条数。"""
        n = 0
        for step in self.steps:
            refs: dict[str, Any] = dict(step.refs)
            refs["_ts_iso"] = step.ts.isoformat()
            storage.os_audit_append(
                self.run_id, step.phase, step.detail, refs
            )
            n += 1
        return n
