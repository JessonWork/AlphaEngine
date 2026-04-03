"""对外可用的情报摘要子集（API / Webhook 复用，002）。"""
from __future__ import annotations

import json
from typing import Any


def intelligence_summary_dict_from_assessment_row(ar: dict) -> dict[str, Any]:
    """与 OpenAPI ``IntelligenceSummary`` 对齐的可读字段；非投资建议表述。"""
    raw_refs = ar.get("fact_refs_json") or "[]"
    try:
        refs = json.loads(raw_refs) if isinstance(raw_refs, str) else raw_refs
    except json.JSONDecodeError:
        refs = []
    if not isinstance(refs, list):
        refs = []
    refs_out = [str(x) for x in refs if x is not None][:48]
    try:
        conf = float(ar.get("confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    conf = max(0.0, min(1.0, conf))
    pk = ar.get("id")
    if pk is None:
        raise ValueError("assessment row missing id")
    pub = ar.get("public_assessment_id")
    return {
        "intelligence_assessment_id": int(pk),
        "public_assessment_id": str(pub) if pub else None,
        "source_agreement": str(ar.get("source_agreement") or "unknown"),
        "confidence": round(conf, 4),
        "subject_type": str(ar.get("subject_type") or ""),
        "assessment_kind": str(ar.get("assessment_kind") or ""),
        "fact_refs": refs_out,
    }
