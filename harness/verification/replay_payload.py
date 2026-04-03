"""
H-2：`replay` / `simulation` / `risk_check` 入库前对 `payload` 的约定与归一。

盒 3：便于 Assurance 场景库、固定输入包与审计侧对齐；**不写死业务 JSON**，
仅约定若干 **可选** 键名；其余键原样保留（`additionalProperties`）。
"""
from __future__ import annotations

import os
from typing import Any

# 与 OpenAPI `HarnessVerificationPayload`、产品文档对齐的 **建议** 键（皆非强制）。
HARNESS_PAYLOAD_OPTIONAL_KEYS: frozenset[str] = frozenset(
    {
        "scenario_id",  # 场景锚点（可与请求体顶层 `scenario_id` 合并）
        "input_ref",  # 固定输入包 id / URI / 快照指针
        "case_version",  # 场景或夹具版本（semver 或 opaque string）
        "artifact_uri",  # 产物或日志存储位置（仅审计引用，不执行）
        "notes",  # 人读说明
        "checks",  # risk_check：字符串列表（工程惯例）
    }
)


def merge_top_level_harness_fields_into_payload(
    payload: dict[str, Any] | None,
    *,
    scenario_id: str | None = None,
    input_ref: str | None = None,
    case_version: str | None = None,
    artifact_uri: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """
    将顶层便利字段写入 `payload`，**不覆盖** 已存在的 `payload` 同名键。
    空串与纯空白视为未提供。
    """
    out: dict[str, Any] = dict(payload) if payload else {}
    pairs: tuple[tuple[str, str | None], ...] = (
        ("scenario_id", scenario_id),
        ("input_ref", input_ref),
        ("case_version", case_version),
        ("artifact_uri", artifact_uri),
        ("notes", notes),
    )
    for key, raw in pairs:
        if raw is None:
            continue
        s = str(raw).strip()
        if not s or key in out:
            continue
        out[key] = s
    return out


def harness_replay_simulation_require_input_ref() -> bool:
    """若开启，则 `replay` / `simulation` 归并后的 `payload` 须含非空 `input_ref`。"""
    v = (os.environ.get("SIGNALX_HARNESS_REQUIRE_INPUT_REF") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def validate_replay_simulation_payload_if_strict(
    trace_kind: str,
    payload: dict[str, Any],
) -> None:
    """
    可选硬门禁：见 ``SIGNALX_HARNESS_REQUIRE_INPUT_REF``。
    不合规时抛出 ``ValueError``（API 映射为 400）。
    """
    if not harness_replay_simulation_require_input_ref():
        return
    k = (trace_kind or "").strip().lower()
    if k not in ("replay", "simulation"):
        return
    ref = payload.get("input_ref")
    if ref is None or not str(ref).strip():
        raise ValueError(
            "H-2: replay/simulation requires non-empty input_ref in payload "
            "(top-level `input_ref` or payload.input_ref; "
            "unset SIGNALX_HARNESS_REQUIRE_INPUT_REF to disable)"
        )
