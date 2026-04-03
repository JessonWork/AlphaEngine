"""多源一致性（002 情报层）：规则可逐步替换为特征/模型。"""
from __future__ import annotations

import enum
from collections.abc import Sequence


class SourceAgreement(str, enum.Enum):
    ALIGNED = "aligned"
    PARTIAL = "partial"
    CONFLICT = "conflict"
    SINGLE_SOURCE = "single_source"
    UNKNOWN = "unknown"


def agreement_from_facts(
    fact_refs: Sequence[str],
    *,
    source_degraded: bool = False,
) -> SourceAgreement:
    """
    由事实引用条数粗判一致性（桩实现）。

    - ``source_degraded`` 为 True 时强制 ``UNKNOWN``（补给健康，见 FR-002-N3）。
    """
    if source_degraded:
        return SourceAgreement.UNKNOWN
    refs = [((r or "").strip()) for r in fact_refs if (r or "").strip()]
    n = len(refs)
    if n == 0:
        return SourceAgreement.UNKNOWN
    if n == 1:
        return SourceAgreement.SINGLE_SOURCE
    # TODO(002): 按所/链/X 语义拆分为 PARTIAL / CONFLICT / ALIGNED
    return SourceAgreement.PARTIAL
