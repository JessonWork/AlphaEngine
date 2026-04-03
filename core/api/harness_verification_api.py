"""H-2：Harness verification traces 的 Pydantic 模型与行映射（与 OpenAPI 对齐）。"""
from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field


class HarnessVerificationTraceCreateBody(BaseModel):
    """H-2：留痕须可关联 feature_manifest_hash、策略 version、intent_id（可选）。"""

    trace_kind: Literal["replay", "simulation", "risk_check"]
    feature_manifest_hash: str = Field(min_length=8, max_length=256)
    strategy_id: str = Field(min_length=1, max_length=256)
    strategy_version: int = Field(default=1, ge=1)
    intent_id: int | None = Field(default=None, ge=1)
    scenario_id: str | None = Field(
        default=None,
        max_length=256,
        description="场景锚点；若 `payload` 尚无 `scenario_id` 则写入",
    )
    input_ref: str | None = Field(
        default=None,
        max_length=512,
        description="固定输入包 / 快照指针（`replay`·`simulation` 建议）；不覆盖 payload 同名键",
    )
    case_version: str | None = Field(
        default=None,
        max_length=128,
        description="场景或夹具版本；不覆盖 payload 同名键",
    )
    artifact_uri: str | None = Field(
        default=None,
        max_length=512,
        description="审计用产物 URI（只读引用）；不覆盖 payload 同名键",
    )
    notes: str | None = Field(
        default=None,
        max_length=4000,
        description="人读说明；不覆盖 payload 同名键",
    )
    payload: dict[str, Any] = Field(
        default_factory=dict,
        description="自由扩展；建议使用 `HarnessVerificationPayload` 文档中的键",
    )


def harness_trace_row_to_item(row: dict) -> dict:
    raw = row.get("payload_json")
    try:
        payload = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    return {
        "trace_id": row["id"],
        "trace_kind": row["trace_kind"],
        "intent_id": row.get("intent_id"),
        "feature_manifest_hash": row["feature_manifest_hash"],
        "strategy_id": row["strategy_id"],
        "strategy_version": row["strategy_version"],
        "payload": payload,
        "created_at": row.get("created_at"),
    }
