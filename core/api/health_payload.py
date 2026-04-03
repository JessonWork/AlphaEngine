"""`/health` 响应中的摘要与截断逻辑（无密钥字段）。"""
from __future__ import annotations

import json
from typing import Any

_MAX_PIPELINE_ROUND_HEALTH_JSON_BYTES = 16_384


def _health_source_health_payload(raw: object) -> dict[str, Any]:
    """
    将 `Storage.get_source_health()` 转为可公开展示的 JSON（无密钥字段）。
    错误文案截断，避免异常堆栈误入 bot_metadata 时撑爆响应。
    """
    if not isinstance(raw, dict):
        return {}
    out: dict[str, Any] = {}
    for name, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        e: dict[str, Any] = {}
        for k in (
            "last_ok_at",
            "last_run_at",
            "last_items",
            "last_new",
            "consecutive_failures",
            "backoff_until",
        ):
            if k in entry and entry[k] is not None:
                e[k] = entry[k]
        err = entry.get("last_error")
        if err is not None:
            e["last_error"] = str(err)[:300]
        out[str(name)] = e
    return out


def health_pipeline_round_snapshot(raw: object) -> dict[str, Any] | None:
    """
    将 `get_pipeline_*_round_snapshot()` 结果并入 /health：截断长字符串，
    序列化过大则仅保留元数据 + sources 键名，避免异常 metadata 撑爆响应。
    """
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return None

    def _trim(obj: Any, depth: int = 0) -> Any:
        if depth > 14:
            return None
        if obj is None or isinstance(obj, (bool, int, float)):
            return obj
        if isinstance(obj, str):
            return obj[:400] if len(obj) > 400 else obj
        if isinstance(obj, dict):
            return {str(k): _trim(v, depth + 1) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_trim(v, depth + 1) for v in obj[:500]]
        return str(obj)[:200]

    trimmed = _trim(raw)
    if not isinstance(trimmed, dict):
        return None
    try:
        blob = json.dumps(trimmed, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError):
        return {
            "schema_version": raw.get("schema_version")
            if isinstance(raw.get("schema_version"), int)
            else 1,
            "kind": str(raw.get("kind") or "")[:32],
            "finished_at": str(raw.get("finished_at") or "")[:48],
            "truncated": True,
            "error": "non_serializable_snapshot",
        }
    if len(blob) > _MAX_PIPELINE_ROUND_HEALTH_JSON_BYTES:
        sources = trimmed.get("sources")
        keys = list(sources.keys()) if isinstance(sources, dict) else []
        return {
            "schema_version": trimmed.get("schema_version", 1),
            "kind": trimmed.get("kind"),
            "finished_at": trimmed.get("finished_at"),
            "truncated": True,
            "sources_keys": keys[:80],
        }
    return trimmed
