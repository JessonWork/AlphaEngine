"""
Listing + on-chain fusion (Signal Engine design §6): deterministic merge, no new facts.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import TYPE_CHECKING, Any

from ...intelligence.normalization.models import ExchangeAnnouncement
from .engine import (
    ENGINE_SCHEMA_VERSION,
    EngineConfig,
    event_type_to_engine_kind,
    load_engine_config,
    severity_from_score,
)

if TYPE_CHECKING:
    from ...intelligence.storage import Storage

logger = logging.getLogger(__name__)

FUSED_KIND = "FUSED_LISTING_ONCHAIN"


def fusion_signal_key(ex_engine_id: int, scored_signal_id: int) -> str:
    base = f"{FUSED_KIND}|{int(ex_engine_id)}|{int(scored_signal_id)}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def compute_fused_score(exchange_engine_score: float, chain_tier: str) -> float:
    """在所引擎分之上按链上档加有限 bonus，封顶 100。"""
    tr = (chain_tier or "C").strip().upper()[:1]
    bonus = {"S": 12.0, "A": 8.0, "B": 4.0}.get(tr, 0.0)
    return round(min(100.0, float(exchange_engine_score) + bonus), 2)


def _normalize_symbol_from_rows(ex_row: dict, ch_row: dict) -> str:
    s = (ch_row.get("symbol") or "").strip().upper()
    if s:
        return s
    try:
        sj = json.loads(ex_row.get("subject_json") or "{}")
        s = (sj.get("token") or sj.get("symbol") or "").strip().upper()
    except (json.JSONDecodeError, TypeError):
        return ""
    return s


def _persist_fusion(
    storage: "Storage",
    ex_row: dict,
    ch_row: dict,
    ec: EngineConfig,
) -> dict[str, Any] | None:
    ex_id = int(ex_row["id"])
    sid = int(ch_row["id"])
    sym = _normalize_symbol_from_rows(ex_row, ch_row)
    if not sym:
        return None
    sk = fusion_signal_key(ex_id, sid)
    ch_tier = str(ch_row.get("tier") or "C")
    score = compute_fused_score(float(ex_row.get("score") or 0.0), ch_tier)
    sev = severity_from_score(score, ec.severities)
    subject = {
        "symbol": sym,
        "fusion": True,
        "exchange_listing_engine_id": ex_id,
        "scored_signal_id": sid,
    }
    evidence: list[dict[str, Any]] = [
        {"kind": "engine_exchange_listing", "engine_signal_id": ex_id},
        {
            "kind": "scored_chain_pool",
            "scored_signal_id": sid,
            "tier": ch_tier,
            "chain": ch_row.get("chain"),
            "token_address": ch_row.get("token_address"),
        },
    ]
    features = {
        "fusion": True,
        "exchange_engine_score": float(ex_row.get("score") or 0.0),
        "chain_tier": ch_tier,
        "chain_total_score": ch_row.get("total_score"),
    }
    i2s_raw = ex_row.get("intelligence_assessment_id")
    i2s: int | None = int(i2s_raw) if i2s_raw is not None else None
    eid = storage.insert_engine_signal(
        signal_key=sk,
        kind=FUSED_KIND,
        subject_json=json.dumps(subject, ensure_ascii=False),
        severity_tier=sev,
        score=float(score),
        evidence_json=json.dumps(evidence, ensure_ascii=False),
        features_json=json.dumps(features, ensure_ascii=False),
        announcement_id=ex_row.get("announcement_id"),
        exchange_signal_id=ex_row.get("exchange_signal_id"),
        url=str(ex_row.get("url") or ""),
        schema_version=ENGINE_SCHEMA_VERSION,
        merge_key=f"{FUSED_KIND}|{sym}",
        intelligence_assessment_id=i2s,
    )
    if eid is None:
        return None
    logger.info(
        "Signal fusion %s: ex_engine=%s scored=%s symbol=%s score=%s",
        FUSED_KIND,
        ex_id,
        sid,
        sym,
        score,
    )
    row_f = storage.api_get_engine_signal_by_id(eid)
    puf = (row_f or {}).get("public_signal_id")
    out: dict[str, Any] = {
        "engine_signal_id": eid,
        "signal_key": sk,
        "kind": FUSED_KIND,
        "score": float(score),
        "severity_tier": sev,
        "fusion": True,
        "symbol": sym,
        "exchange_listing_engine_id": ex_id,
        "scored_signal_id": sid,
    }
    if puf:
        out["public_signal_id"] = str(puf)
    if i2s is not None:
        out["intelligence_assessment_id"] = int(i2s)
    return out


def _listing_severity_ok(block: dict, ec: EngineConfig) -> bool:
    need = {"S": 4, "A": 3, "B": 2, "C": 1}.get(
        (ec.fusion_listing_min_severity or "A").strip().upper()[:1], 3
    )
    got = {"S": 4, "A": 3, "B": 2, "C": 1}.get(
        (block.get("severity_tier") or "C").strip().upper()[:1], 1
    )
    return got >= need


def _chain_tier_ok(tier: str, ec: EngineConfig) -> bool:
    need = {"S": 3, "A": 2, "B": 1, "C": 0}.get(
        (ec.fusion_chain_min_tier or "B").strip().upper()[:1], 1
    )
    got = {"S": 3, "A": 2, "B": 1, "C": 0}.get(
        (tier or "C").strip().upper()[:1], 0
    )
    return got >= need


def try_fusion_after_exchange(
    storage: "Storage",
    *,
    engine_block: dict[str, Any],
    ann: ExchangeAnnouncement,
    ec: EngineConfig | None = None,
) -> dict[str, Any] | None:
    """新 Listing 引擎写入后：若链上已有同币种达标快照则合成 FUSED。"""
    cfg = ec or load_engine_config()
    if not cfg.fusion_enabled:
        return None
    kind = event_type_to_engine_kind(ann.event_type)
    if kind != "EXCHANGE_LISTING":
        return None
    if not _listing_severity_ok(engine_block, cfg):
        return None
    sym = (ann.token or ann.symbol or "").strip()
    if not sym:
        return None
    ex_id = int(engine_block["engine_signal_id"])
    ex_row = storage.api_get_engine_signal_by_id(ex_id)
    if not ex_row:
        return None
    ch_row = storage.find_recent_scored_for_fusion(
        symbol=sym,
        hours=cfg.fusion_window_hours,
        min_tier=cfg.fusion_chain_min_tier,
    )
    if not ch_row:
        return None
    return _persist_fusion(storage, ex_row, ch_row, cfg)


def try_fusion_after_chain(
    storage: "Storage",
    *,
    scored_signal_id: int | None,
    symbol: str | None,
    chain_tier: str,
    ec: EngineConfig | None = None,
) -> dict[str, Any] | None:
    """链上快照更新后：若时间窗内有所上 Listing 引擎则合成 FUSED。"""
    cfg = ec or load_engine_config()
    if not cfg.fusion_enabled or not scored_signal_id:
        return None
    if not _chain_tier_ok(chain_tier, cfg):
        return None
    sym = (symbol or "").strip()
    if not sym:
        return None
    ch_row = storage.api_get_scored_signal_by_id(int(scored_signal_id))
    if not ch_row:
        return None
    ex_row = storage.find_recent_engine_listing_for_fusion(
        symbol=sym,
        hours=cfg.fusion_window_hours,
        min_severity=cfg.fusion_listing_min_severity,
    )
    if not ex_row:
        return None
    return _persist_fusion(storage, ex_row, ch_row, cfg)
