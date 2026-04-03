"""PRD §5 统一信号视图：链上 scored + 交所 engine 合并与单条解析。"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException

from ..intelligence.assessment.public_summary import (
    intelligence_summary_dict_from_assessment_row,
)
from ..intelligence.storage import Storage

SIGNAL_CONTRACT_SCHEMA_VERSION = 1


def _prd15_signal_id(row: dict, *, legacy_prefix: str) -> str:
    """PRD §5：持久化 ULID；无主键占位时回退为 `scored:id`（仅迁移前）。"""
    raw = row.get("public_signal_id")
    if raw is not None and str(raw).strip():
        return str(raw).strip()
    pk = row.get("id")
    return f"{legacy_prefix}:{pk}"


def _iso_ts_sort_value(s: object | None) -> float:
    if s is None:
        return 0.0
    raw = str(s).strip()
    if not raw:
        return 0.0
    try:
        t = raw.replace("Z", "+00:00")
        return datetime.fromisoformat(t).timestamp()
    except Exception:
        return 0.0


def _parse_iso_utc(s: object | None) -> datetime | None:
    if s is None:
        return None
    raw = str(s).strip()
    if not raw:
        return None
    try:
        t = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(t)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _valid_to_for_listing_flow(valid_from_raw: object | None) -> str | None:
    """
    PRD §5 `valid_to`：链上 listing_flow 与 `horizon=24h` 对齐，取 valid_from + 24h（UTC Z）；
    时间不可解析则 null（由上游补全 scored_at / created_at 可改善）。
    """
    dt = _parse_iso_utc(valid_from_raw)
    if dt is None:
        return None
    end = dt + timedelta(hours=24)
    return end.strftime("%Y-%m-%dT%H:%M:%SZ")


def _symbol_from_subject_json(subject_json: str | None) -> str | None:
    if not subject_json:
        return None
    try:
        o = json.loads(subject_json)
        if isinstance(o, dict):
            v = o.get("symbol") or o.get("token")
            return str(v) if v is not None else None
    except json.JSONDecodeError:
        return None
    return None
def _confidence_0_1_from_score(score: object) -> float:
    try:
        x = float(score)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(x):
        return 0.0
    return max(0.0, min(1.0, x / 100.0))


def _risk_level_from_tier(tier: object) -> str:
    x = str(tier or "C").strip().upper()[:1]
    if x == "S":
        return "high"
    if x == "A":
        return "medium"
    return "low"


def _provenance_subset_from_dict(p: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "pipeline_segment",
        "feature_manifest_applied_hash",
        "feature_manifest_applied_count",
        "feature_manifest_builtin_hash",
        "feature_manifest_matches_builtin",
        "feature_manifest_builtin_count",
    )
    return {k: p[k] for k in keys if k in p}


def _features_from_provenance_dict(
    p: dict[str, Any], *, limit: int = 24
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    numeric_keys = (
        "feat_return_1bar",
        "f_okx_daily_return",
        "chain_f_okx_daily_return",
        "chain_okx_score_blend_weight",
        "okx_score_blend_weight",
    )
    for key in numeric_keys:
        if key not in p or len(out) >= limit:
            continue
        v = p[key]
        if isinstance(v, (int, float)) and math.isfinite(float(v)):
            out.append({"name": key, "version": "1", "value": float(v)})
    for hk in ("feature_manifest_applied_hash", "feature_manifest_builtin_hash"):
        if hk in p and p[hk] is not None and len(out) < limit:
            out.append({"name": hk, "version": "1", "value": str(p[hk])})
    return out[:limit]


def _features_from_engine_features_json(
    raw: str | None, *, limit: int = 16
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not raw:
        return out
    try:
        feat = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        return out
    if not isinstance(feat, dict):
        return out
    skip = {
        "weights",
        "feature_provenance",
        "instant_priority_tier",
        "engine_kind",
        "merge_count",
        "merge_score_prev",
        "merge_score_new_event",
        "raw_exchange_ticker",
    }
    for k, v in feat.items():
        if k in skip or len(out) >= limit:
            continue
        if isinstance(v, (int, float)) and math.isfinite(float(v)):
            out.append({"name": k, "version": "1", "value": float(v)})
    return out


def _prd15_fields_scored(row: dict) -> dict[str, Any]:
    prov_obj: dict[str, Any] = {}
    raw_p = row.get("provenance_json")
    if raw_p:
        try:
            prov_obj = json.loads(raw_p) if isinstance(raw_p, str) else raw_p
        except json.JSONDecodeError:
            prov_obj = {}
    if not isinstance(prov_obj, dict):
        prov_obj = {}
    vf = row.get("scored_at") or row.get("created_at")
    return {
        "signal_id": _prd15_signal_id(row, legacy_prefix="scored"),
        "contract_schema_version": SIGNAL_CONTRACT_SCHEMA_VERSION,
        "type": "listing_flow",
        "asset_id": row.get("token_address"),
        "direction": "neutral",
        "confidence": round(_confidence_0_1_from_score(row.get("total_score")), 4),
        "horizon": "24h",
        "risk_level": _risk_level_from_tier(row.get("tier")),
        "features": _features_from_provenance_dict(prov_obj),
        "valid_from": vf,
        "valid_to": _valid_to_for_listing_flow(vf),
        "provenance": _provenance_subset_from_dict(prov_obj),
    }


def _prd15_fields_engine(row: dict) -> dict[str, Any]:
    subj = _symbol_from_subject_json(row.get("subject_json"))
    feats = _features_from_engine_features_json(row.get("features_json"))
    prov_fp: dict[str, Any] = {}
    raw_f = row.get("features_json")
    if raw_f:
        try:
            fj = json.loads(raw_f) if isinstance(raw_f, str) else raw_f
            if isinstance(fj, dict):
                fp = fj.get("feature_provenance")
                if isinstance(fp, dict):
                    prov_fp = _provenance_subset_from_dict(fp)
        except json.JSONDecodeError:
            pass
    return {
        "signal_id": _prd15_signal_id(row, legacy_prefix="engine"),
        "contract_schema_version": SIGNAL_CONTRACT_SCHEMA_VERSION,
        "type": "listing_event",
        "asset_id": subj,
        "direction": "neutral",
        "confidence": round(_confidence_0_1_from_score(row.get("score")), 4),
        "horizon": "immediate",
        "risk_level": _risk_level_from_tier(row.get("severity_tier")),
        "features": feats,
        "valid_from": row.get("created_at"),
        "valid_to": None,
        "provenance": prov_fp,
    }


def _evidence_scored(row: dict) -> list[dict]:
    u = row.get("dex_url")
    return [{"url": str(u), "kind": "dex"}] if u else []


def _evidence_engine(row: dict) -> list[dict]:
    out: list[dict] = []
    u = row.get("url")
    if u:
        out.append({"url": str(u), "kind": "primary"})
    try:
        raw = row.get("evidence_json")
        if not raw:
            return out
        data = json.loads(raw) if isinstance(raw, str) else raw
        if isinstance(data, list):
            for x in data:
                if isinstance(x, dict) and x.get("url"):
                    out.append({"url": str(x["url"]), "kind": "evidence"})
                elif isinstance(x, str) and x.startswith("http"):
                    out.append({"url": x, "kind": "evidence"})
    except (json.JSONDecodeError, TypeError):
        pass
    return out


def _attach_intelligence_summary_if_present(
    st: Storage,
    unified: dict[str, Any],
    row: dict,
) -> None:
    raw = row.get("intelligence_assessment_id")
    if raw is None:
        return
    try:
        aid = int(raw)
    except (TypeError, ValueError):
        return
    if aid < 1:
        return
    ar = st.get_intelligence_assessment_by_id(aid)
    if ar is None:
        return
    try:
        unified["intelligence_summary"] = (
            intelligence_summary_dict_from_assessment_row(ar)
        )
    except (TypeError, ValueError):
        return


def _finalize_unified_from_scored(st: Storage, row: dict) -> dict:
    u = _unify_scored_for_feed(row)
    _attach_intelligence_summary_if_present(st, u, row)
    return u


def _finalize_unified_from_engine(st: Storage, row: dict) -> dict:
    u = _unify_engine_for_feed(row)
    _attach_intelligence_summary_if_present(st, u, row)
    return u


def _unify_scored_for_feed(row: dict) -> dict:
    sid = row.get("id")
    ts = _iso_ts_sort_value(row.get("scored_at") or row.get("created_at"))
    out: dict[str, Any] = {
        "_sort_ts": ts,
        "signal_ref": f"scored:{sid}",
        "surface_type": "flow",
        "feed": "chain",
        "chain": row.get("chain"),
        "symbol": row.get("symbol"),
        "tier": row.get("tier"),
        "kind": None,
        "title": f"{row.get('symbol') or '?'} · {row.get('chain') or '?'} · tier {row.get('tier')}",
        "evidence": _evidence_scored(row),
        "row_id": sid,
        "source_table": "scored_signals",
    }
    out.update(_prd15_fields_scored(row))
    return out


def _unify_engine_for_feed(row: dict) -> dict:
    eid = row.get("id")
    ts = _iso_ts_sort_value(row.get("created_at"))
    sym = _symbol_from_subject_json(row.get("subject_json"))
    kind = row.get("kind")
    out: dict[str, Any] = {
        "_sort_ts": ts,
        "signal_ref": f"engine:{eid}",
        "surface_type": "event",
        "feed": "exchange",
        "chain": None,
        "symbol": sym,
        "tier": row.get("severity_tier"),
        "kind": kind,
        "title": f"{kind or 'engine'} · {sym or '—'} · {row.get('severity_tier') or '?'}",
        "evidence": _evidence_engine(row),
        "row_id": eid,
        "source_table": "engine_signals",
    }
    out.update(_prd15_fields_engine(row))
    return out


def _unified_signal_item_by_public_id(st: Storage, public_id: str) -> dict[str, Any] | None:
    """先 ``scored_signals`` 再 ``engine_signals``；返回单条 Unified 字典（无 ``_sort_ts``）。"""
    raw = (public_id or "").strip()
    if not raw:
        return None
    row = st.api_get_scored_signal_by_public_id(raw)
    if row is not None:
        u = _finalize_unified_from_scored(st, row)
        u.pop("_sort_ts", None)
        return u
    row = st.api_get_engine_signal_by_public_id(raw)
    if row is not None:
        u = _finalize_unified_from_engine(st, row)
        u.pop("_sort_ts", None)
        return u
    return None


def _collect_unified_signals(
    st: Storage,
    *,
    limit: int,
    feed: str,
    chain: str | None,
) -> list[dict]:
    fd = (feed or "all").strip().lower()
    if fd not in ("all", "chain", "exchange"):
        raise HTTPException(
            status_code=400,
            detail="feed must be all, chain, or exchange",
        )
    ch = (chain or "").strip() or None

    if fd == "chain":
        rows = [
            _finalize_unified_from_scored(st, r)
            for r in st.api_list_scored_signals_recent(limit=limit, chain=ch)
        ]
    elif fd == "exchange":
        rows = [
            _finalize_unified_from_engine(st, r)
            for r in st.api_list_engine_signals_recent(limit=limit)
        ]
    else:
        scored_part = [
            _finalize_unified_from_scored(st, r)
            for r in st.api_list_scored_signals_recent(limit=limit, chain=ch)
        ]
        eng_part = [
            _finalize_unified_from_engine(st, r)
            for r in st.api_list_engine_signals_recent(limit=limit)
        ]
        rows = scored_part + eng_part
        rows.sort(
            key=lambda x: (x.get("_sort_ts") or 0.0, x.get("row_id") or 0),
            reverse=True,
        )
        rows = rows[:limit]

    for r in rows:
        r.pop("_sort_ts", None)
    return rows


finalize_unified_from_scored = _finalize_unified_from_scored
finalize_unified_from_engine = _finalize_unified_from_engine
collect_unified_signals = _collect_unified_signals
unified_signal_item_by_public_id = _unified_signal_item_by_public_id
