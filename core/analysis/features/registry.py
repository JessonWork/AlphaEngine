"""FeatureDefinition 注册表：与 `data-model.md` §1.2 对齐；首版为内存 + 可选 JSON 文件。

`feature_manifest_hash` / `builtin_feature_registry_dict` 与 `POST /v1/backtests` 的请求字段同源（见 `PYTHON-PACKAGE-MAP.md` 盒 2）。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Collection, Sequence


@dataclass(frozen=True)
class FeatureDefinition:
    feature_id: str
    version: str
    sql_or_module_ref: str
    deps: tuple[str, ...] = ()


BUILTIN_FEATURE_DEFINITIONS: tuple[FeatureDefinition, ...] = (
    FeatureDefinition(
        feature_id="raw.exchange.ticker",
        version="1",
        sql_or_module_ref="core.intelligence.ingestion.fetchers:RawTickerSnapshot",
        deps=(),
    ),
    FeatureDefinition(
        feature_id="feat.return_1bar",
        version="1",
        sql_or_module_ref="core.analysis.features:Return1Bar",
        deps=("raw.exchange.ticker",),
    ),
)


def _record(d: FeatureDefinition) -> dict[str, Any]:
    return {
        "deps": list(d.deps),
        "feature_id": d.feature_id,
        "sql_or_module_ref": d.sql_or_module_ref,
        "version": d.version,
    }


def _validate_unique(defs: Sequence[FeatureDefinition]) -> None:
    seen: set[tuple[str, str]] = set()
    for d in defs:
        key = (d.feature_id.strip(), d.version.strip())
        if not key[0] or not key[1]:
            raise ValueError("feature_id and version must be non-empty")
        if key in seen:
            raise ValueError(f"duplicate feature: {key[0]}@{key[1]}")
        seen.add(key)


def feature_manifest_hash(definitions: Sequence[FeatureDefinition]) -> str:
    """对特征集合做规范化 JSON 后 SHA256（hex），用于 `BacktestRun.feature_manifest_hash` 等。"""
    _validate_unique(definitions)
    recs = sorted(
        (_record(d) for d in definitions),
        key=lambda r: (r["feature_id"], r["version"]),
    )
    payload = json.dumps(recs, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_feature_definitions(path: Path | str) -> tuple[FeatureDefinition, ...]:
    """从 JSON 数组加载；每项含 `feature_id`,`version`,`sql_or_module_ref`，可选 `deps`（字符串列表）。"""
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("feature definitions file must be a JSON array")
    out: list[FeatureDefinition] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"definitions[{i}] must be an object")
        try:
            fid = str(item["feature_id"]).strip()
            ver = str(item["version"]).strip()
            ref = str(item["sql_or_module_ref"]).strip()
        except KeyError as e:
            raise ValueError(f"definitions[{i}] missing field: {e}") from e
        deps_raw = item.get("deps", [])
        if deps_raw is None:
            deps_raw = []
        if not isinstance(deps_raw, list) or not all(isinstance(x, str) for x in deps_raw):
            raise ValueError(f"definitions[{i}].deps must be a list of strings")
        out.append(
            FeatureDefinition(
                feature_id=fid,
                version=ver,
                sql_or_module_ref=ref,
                deps=tuple(str(x).strip() for x in deps_raw if str(x).strip()),
            )
        )
    _validate_unique(out)
    return tuple(out)


def builtin_feature_registry_dict() -> dict[str, Any]:
    """内置特征注册表快照（与回测 `feature_manifest_hash` 同源算法）。"""
    items = [_record(d) for d in BUILTIN_FEATURE_DEFINITIONS]
    h = feature_manifest_hash(BUILTIN_FEATURE_DEFINITIONS)
    return {
        "count": len(items),
        "feature_manifest_hash": h,
        "items": items,
    }


def builtin_definitions_subset(*feature_ids: str) -> tuple[FeatureDefinition, ...]:
    """按 ``BUILTIN_FEATURE_DEFINITIONS`` 的稳定顺序，取出给定 ``feature_id`` 的子集。"""
    want = {str(x).strip() for x in feature_ids if str(x).strip()}
    if not want:
        return ()
    return tuple(d for d in BUILTIN_FEATURE_DEFINITIONS if d.feature_id in want)


def signal_feature_provenance(
    *,
    pipeline_segment: str,
    applied: Collection[FeatureDefinition] = (),
) -> dict[str, Any]:
    """持久化信号侧血缘：内置注册表快照 + 本管线实际参与哈希的 ``FeatureDefinition`` 子集。

    ``feature_manifest_applied_hash`` / ``feature_manifest_applied_count`` 与
    ``POST /v1/backtests`` 的 ``feature_manifest_hash`` 使用同一算法；
    ``feature_manifest_matches_builtin`` 当且仅当 *applied 覆盖整套内置定义* 时为 True。
    当前链上所级加权路径默认 ``applied=()``（诚实表明尚未接入注册表内特征实现）。
    """
    reg = builtin_feature_registry_dict()
    builtin_h = reg["feature_manifest_hash"]
    applied_t = tuple(applied)
    applied_h = feature_manifest_hash(applied_t)
    return {
        "feature_manifest_builtin_hash": builtin_h,
        "feature_manifest_builtin_count": int(reg["count"]),
        "pipeline_segment": str(pipeline_segment),
        "feature_manifest_applied_hash": applied_h,
        "feature_manifest_applied_count": len(applied_t),
        "feature_manifest_matches_builtin": applied_h == builtin_h,
    }
