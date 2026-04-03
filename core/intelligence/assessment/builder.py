"""由已入库事实构建 ``IntelligenceAssessment``（002 I2 挂接）。"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, TYPE_CHECKING

from ...analysis.signals.scoring import ChainSignal
from ...domain.facts import FactEnvelope
from ..normalization.models import ExchangeAnnouncement
from .agreement import SourceAgreement, agreement_from_facts
from .fact_ref import announcement_fact_ref, scored_signal_fact_ref
from .models import IntelligenceAssessment

if TYPE_CHECKING:
    from ..storage import Storage

ASSESSMENT_KIND_EXCHANGE_LISTING = "exchange_listing_v1"
SUBJECT_TYPE_EXCHANGE_LISTING = "exchange_listing"

_CHAIN_PIPELINE_SOURCES = ("GeckoTerminal", "ApifyX")

# T-123：补给降级时局势置信硬顶 + payload.source_health_factor
_DEGRADED_CONFIDENCE_CAP = 0.42
_SOURCE_HEALTH_FACTOR_OK = 1.0
_SOURCE_HEALTH_FACTOR_DEGRADED = 0.45


def _apply_source_health_factor(
    base_confidence: float,
    degraded: bool,
    payload: dict[str, Any],
) -> float:
    """写入 ``source_health_factor``，并在 degraded 时压低 ``confidence``。"""
    b = max(0.0, min(1.0, float(base_confidence)))
    if degraded:
        payload["source_health_factor"] = _SOURCE_HEALTH_FACTOR_DEGRADED
        return max(0.0, min(b, _DEGRADED_CONFIDENCE_CAP))
    payload["source_health_factor"] = _SOURCE_HEALTH_FACTOR_OK
    return b


def chain_ingest_source_degraded(storage: Storage) -> bool:
    """链上采集常用源（Gecko / Apify）任一处于退避或连续失败则视为降级。"""
    for src in _CHAIN_PIPELINE_SOURCES:
        if exchange_fetch_source_degraded(storage, src):
            return True
    return False


def chain_intel_source_health_payload(storage: Storage) -> dict[str, Any]:
    """写入 assessment.payload，便于追溯当时补给状态。"""
    h = storage.get_source_health()
    out: dict[str, Any] = {}
    for src in _CHAIN_PIPELINE_SOURCES:
        e = h.get(src)
        if isinstance(e, dict):
            out[src] = dict(e)
    return out


def exchange_fetch_source_degraded(storage: Storage, exchange: str) -> bool:
    """``record_fetch_health`` 写入的退避/失败 streak 为 True 时视为补给降级。"""
    ex = (exchange or "").strip()
    if not ex:
        return False
    h = storage.get_source_health()
    entry = h.get(ex)
    if not isinstance(entry, dict):
        return False
    if int(entry.get("consecutive_failures") or 0) > 0:
        return True
    bu = entry.get("backoff_until")
    if not bu:
        return False
    raw = str(bu).strip()
    t = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) < dt.astimezone(timezone.utc)


def _confidence_for_agreement(sa: SourceAgreement) -> float:
    return {
        SourceAgreement.SINGLE_SOURCE: 0.62,
        SourceAgreement.PARTIAL: 0.52,
        SourceAgreement.ALIGNED: 0.78,
        SourceAgreement.CONFLICT: 0.35,
        SourceAgreement.UNKNOWN: 0.42,
    }.get(sa, 0.45)


def exchange_listing_subject_key(ann: ExchangeAnnouncement) -> str:
    ex = (ann.exchange or "").strip() or "UNKNOWN"
    sym = (ann.symbol or ann.token or "UNKNOWN").strip().upper() or "UNKNOWN"
    return f"{ex}:{sym}"


def build_exchange_listing_assessment(
    storage: Storage,
    ann: ExchangeAnnouncement,
    announcement_id: int,
    *,
    source_degraded: bool | None = None,
    fact_envelope: FactEnvelope | None = None,
) -> IntelligenceAssessment:
    fact_refs = (announcement_fact_ref(int(announcement_id)),)
    degraded = (
        bool(source_degraded)
        if source_degraded is not None
        else exchange_fetch_source_degraded(storage, ann.exchange)
    )
    agr = agreement_from_facts(fact_refs, source_degraded=degraded)
    ex_key = (ann.exchange or "").strip()
    health = storage.get_source_health().get(ex_key)
    if not isinstance(health, dict):
        health = {}
    payload: dict[str, Any] = {
        "event_type": ann.event_type.value,
        "url": ann.url,
        "source_health_snapshot": health,
    }
    if fact_envelope is not None:
        payload["fact_envelope"] = {
            "fact_id": fact_envelope.fact_id,
            "fact_type": fact_envelope.fact_type,
            "source": fact_envelope.source,
            "parse_confidence": fact_envelope.confidence,
            "version": fact_envelope.version,
        }
    base_c = _confidence_for_agreement(agr)
    conf = _apply_source_health_factor(base_c, degraded, payload)
    return IntelligenceAssessment(
        subject_type=SUBJECT_TYPE_EXCHANGE_LISTING,
        subject_key=exchange_listing_subject_key(ann),
        assessment_kind=ASSESSMENT_KIND_EXCHANGE_LISTING,
        source_agreement=agr,
        confidence=round(conf, 4),
        fact_refs=fact_refs,
        payload=payload,
    )


def _chain_signal_context(cs: ChainSignal) -> dict[str, Any]:
    """可审计子集（避免把整条原始信号灌入 payload）。"""
    d = asdict(cs)
    for k in ("smart_money_addresses",):
        d.pop(k, None)
    return d


def build_chain_pool_assessment(
    *,
    scored_signal_id: int,
    symbol: str,
    chain: str,
    token_address: str,
    source_degraded: bool = False,
    storage: Storage | None = None,
    chain_signal: ChainSignal | None = None,
    on_main_exchanges: bool | None = None,
    on_secondary_exchanges: bool | None = None,
) -> IntelligenceAssessment:
    """链上池情报；可选 ``ChainSignal`` / CEX 状态 / ``storage`` 健康快照。"""
    ref = scored_signal_fact_ref(scored_signal_id)
    sym = (symbol or "").strip().upper() or "UNKNOWN"
    ch = (chain or "").strip() or "UNKNOWN"
    ta = (token_address or "").strip() or "UNKNOWN"
    agr = agreement_from_facts((ref,), source_degraded=source_degraded)
    payload: dict[str, Any] = {"symbol": sym, "chain": ch, "token_address": ta}
    if chain_signal is not None:
        payload["chain_signal_context"] = _chain_signal_context(chain_signal)
    if on_main_exchanges is not None:
        payload["on_main_exchanges"] = bool(on_main_exchanges)
    if on_secondary_exchanges is not None:
        payload["on_secondary_exchanges"] = bool(on_secondary_exchanges)
    if storage is not None:
        snap = chain_intel_source_health_payload(storage)
        if snap:
            payload["source_health_snapshots"] = snap
    base_c = _confidence_for_agreement(agr)
    conf = _apply_source_health_factor(base_c, source_degraded, payload)
    return IntelligenceAssessment(
        subject_type="chain_pool",
        subject_key=f"{ch}:{ta}",
        assessment_kind="chain_pool_v1",
        source_agreement=agr,
        confidence=round(conf, 4),
        fact_refs=(ref,),
        payload=payload,
    )
