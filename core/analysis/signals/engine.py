"""
Signal Intelligence Engine v1 (exchange domain): weighted explainable score, no LLM.
See docs/plans/2026-03-20-alphaengine-signal-engine-design.md
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TYPE_CHECKING

from ..features.registry import (
    FeatureDefinition,
    signal_feature_provenance,
)
from .okx_builtin_bundle import fetch_okx_builtin_bundle
from ...intelligence.ingestion.fetchers.ticker_snapshot import okx_inst_id_heuristic
from ...intelligence.normalization.models import EventType, ExchangeAnnouncement

if TYPE_CHECKING:
    from ...intelligence.storage import Storage

logger = logging.getLogger(__name__)

ENGINE_SCHEMA_VERSION = 1


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


@dataclass(frozen=True)
class EngineWeights:
    w_source: float = 0.30
    w_impact: float = 0.35
    w_recency: float = 0.30
    w_xcheck: float = 0.05

    def normalized(self) -> "EngineWeights":
        s = self.w_source + self.w_impact + self.w_recency + self.w_xcheck
        if s <= 0:
            return EngineWeights(0.25, 0.25, 0.25, 0.25)
        return EngineWeights(
            self.w_source / s,
            self.w_impact / s,
            self.w_recency / s,
            self.w_xcheck / s,
        )


@dataclass
class EngineConfig:
    weights: EngineWeights
    exchange_source: dict[str, float]
    impact_by_event: dict[str, float]
    recency_half_life_hours: float
    severities: dict[str, float]  # min_score for S, A, B (C = rest)
    merge_window_minutes: float  # 0 = disable time-window folding
    # listing + on-chain fusion（§6）：见 signal_engine_fusion
    fusion_enabled: bool
    fusion_window_hours: float
    fusion_listing_min_severity: str
    fusion_chain_min_tier: str

    @classmethod
    def defaults(cls) -> "EngineConfig":
        return cls(
            weights=EngineWeights().normalized(),
            exchange_source={
                "Binance": 1.0,
                "OKX": 1.0,
                "Bybit": 1.0,
                "Bitget": 0.78,
                "Gate.io": 0.78,
                "Huobi": 0.78,
                "default": 0.55,
            },
            impact_by_event={
                EventType.SPOT_LISTING.value: 1.0,
                EventType.SPOT_DELISTING.value: 0.82,
                EventType.FUTURES_LISTING.value: 0.88,
                EventType.FUTURES_DELISTING.value: 0.76,
            },
            recency_half_life_hours=18.0,
            severities={"S": 70.0, "A": 50.0, "B": 35.0},
            merge_window_minutes=30.0,
            fusion_enabled=True,
            fusion_window_hours=24.0,
            fusion_listing_min_severity="A",
            fusion_chain_min_tier="B",
        )

    @classmethod
    def from_json_obj(cls, raw: Any) -> "EngineConfig":
        base = cls.defaults()
        if not isinstance(raw, dict):
            return base
        w = raw.get("weights") or {}
        weights = EngineWeights(
            float(w.get("w_source", 0.30)),
            float(w.get("w_impact", 0.35)),
            float(w.get("w_recency", 0.30)),
            float(w.get("w_xcheck", 0.05)),
        ).normalized()
        ex = raw.get("exchange_source")
        exchange_source = dict(base.exchange_source)
        if isinstance(ex, dict):
            for k, v in ex.items():
                try:
                    exchange_source[str(k)] = _clip(float(v), 0.0, 1.0)
                except (TypeError, ValueError):
                    continue
        im = raw.get("impact_by_event")
        impact = dict(base.impact_by_event)
        if isinstance(im, dict):
            for k, v in im.items():
                try:
                    impact[str(k)] = _clip(float(v), 0.0, 1.0)
                except (TypeError, ValueError):
                    continue
        try:
            half_life = float(raw.get("recency_half_life_hours", 18.0))
        except (TypeError, ValueError):
            half_life = 18.0
        half_life = max(1.0, min(168.0, half_life))
        try:
            merge_w = float(raw.get("merge_window_minutes", base.merge_window_minutes))
        except (TypeError, ValueError):
            merge_w = base.merge_window_minutes
        merge_w = max(0.0, min(24 * 60.0, merge_w))
        fe = raw.get("fusion_enabled", base.fusion_enabled)
        if isinstance(fe, str):
            fusion_enabled = fe.strip().lower() in ("1", "true", "yes", "on")
        else:
            fusion_enabled = bool(fe) if fe is not None else base.fusion_enabled
        try:
            fwh = float(raw.get("fusion_window_hours", base.fusion_window_hours))
        except (TypeError, ValueError):
            fwh = base.fusion_window_hours
        fwh = max(1.0, min(168.0, fwh))
        fls = str(raw.get("fusion_listing_min_severity", base.fusion_listing_min_severity) or "A").strip().upper()[:1]
        if fls not in ("S", "A", "B", "C"):
            fls = "A"
        fct = str(raw.get("fusion_chain_min_tier", base.fusion_chain_min_tier) or "B").strip().upper()[:1]
        if fct not in ("S", "A", "B", "C"):
            fct = "B"
        sev = raw.get("severities") or {}
        severities = dict(base.severities)
        if isinstance(sev, dict):
            for letter in ("S", "A", "B"):
                if letter in sev:
                    try:
                        severities[letter] = float(sev[letter])
                    except (TypeError, ValueError):
                        pass
        return cls(
            weights=weights,
            exchange_source=exchange_source,
            impact_by_event=impact,
            recency_half_life_hours=half_life,
            severities=severities,
            merge_window_minutes=merge_w,
            fusion_enabled=fusion_enabled,
            fusion_window_hours=fwh,
            fusion_listing_min_severity=fls,
            fusion_chain_min_tier=fct,
        )


def load_engine_config() -> EngineConfig:
    raw_path = (os.environ.get("SIGNALX_ENGINE_CONFIG") or "").strip()
    if not raw_path:
        return EngineConfig.defaults()
    path = Path(raw_path)
    if not path.is_file():
        logger.warning("SIGNALX_ENGINE_CONFIG not a file: %s (using defaults)", raw_path)
        return EngineConfig.defaults()
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("Failed to load engine config %s: %s", path, e)
        return EngineConfig.defaults()
    return EngineConfig.from_json_obj(obj)


def event_type_to_engine_kind(et: EventType) -> str:
    if et == EventType.SPOT_LISTING:
        return "EXCHANGE_LISTING"
    if et == EventType.SPOT_DELISTING:
        return "EXCHANGE_DELISTING"
    if et == EventType.FUTURES_LISTING:
        return "EXCHANGE_FUTURES_LISTING"
    if et == EventType.FUTURES_DELISTING:
        return "EXCHANGE_FUTURES_DELISTING"
    return "EXCHANGE_OTHER"


def stable_signal_key(kind: str, url: str) -> str:
    base = f"{kind}|{(url or '').strip()}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def engine_merge_key(kind: str, ann: ExchangeAnnouncement) -> str:
    """
    短时窗折叠键：同一所 + 同类事件 + 归一化资产代号（token 或 symbol）。
    无 token/symbol 时用 __NA__，仅同学所同学 kind 公告会折叠。
    """
    ex = (ann.exchange or "").strip()
    raw = (ann.token or ann.symbol or "").strip().upper()
    asset = raw if raw else "__NA__"
    return f"{kind}|{ex}|{asset}"


def _parse_published_at_utc(text: str) -> datetime | None:
    if not text:
        return None
    s = str(text).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _recency_factor(published_at: str, half_life_hours: float, now: datetime) -> float:
    dt = _parse_published_at_utc(published_at)
    if dt is None:
        return 0.65
    age_h = max(0.0, (now - dt).total_seconds() / 3600.0)
    hl = max(1e-6, half_life_hours)
    return float(math.exp(-math.log(2) * age_h / hl))


def _source_factor(exchange: str, m: dict[str, float]) -> float:
    ex = (exchange or "").strip()
    if ex in m:
        return _clip(float(m[ex]), 0.0, 1.0)
    return _clip(float(m.get("default", 0.55)), 0.0, 1.0)


def _impact_factor(event_value: str, m: dict[str, float]) -> float:
    v = (event_value or "").strip()
    if v in m:
        return _clip(float(m[v]), 0.0, 1.0)
    return 0.55


def severity_from_score(score: float, severities: dict[str, float]) -> str:
    s_min = float(severities.get("S", 70.0))
    a_min = float(severities.get("A", 50.0))
    b_min = float(severities.get("B", 35.0))
    if score >= s_min:
        return "S"
    if score >= a_min:
        return "A"
    if score >= b_min:
        return "B"
    return "C"


def _okx_score_blend_weight() -> float:
    """``SIGNALX_ENGINE_OKX_SCORE_WEIGHT``：把日收益因子并入 0–1 combined 的幅度上限（默认 0）。"""
    raw = (os.environ.get("SIGNALX_ENGINE_OKX_SCORE_WEIGHT") or "").strip()
    if not raw:
        return 0.0
    try:
        w = float(raw)
    except ValueError:
        return 0.0
    return _clip(w, 0.0, 0.20)


def compute_exchange_score(
    ann: ExchangeAnnouncement,
    cfg: EngineConfig,
    *,
    now: datetime | None = None,
    f_xcheck: float = 0.0,
    okx_daily_return: float | None = None,
) -> tuple[float, dict[str, Any]]:
    """Return (0–100 score, feature dict for persistence).

    若传入 ``okx_daily_return``（如日 K ``feat.return_1bar``）且环境变量
    ``SIGNALX_ENGINE_OKX_SCORE_WEIGHT>0``，则将收益映射为 [0,1] 因子（0 收益≈0.5），
    以有界增量并入加权组合，不改动默认权重向量（blend 为加在 combined 上的校正项）。
    """
    t = now or datetime.now(timezone.utc)
    w = cfg.weights
    f_src = _source_factor(ann.exchange, cfg.exchange_source)
    f_imp = _impact_factor(ann.event_type.value, cfg.impact_by_event)
    f_rec = _recency_factor(ann.published_at, cfg.recency_half_life_hours, t)
    fx = _clip(float(f_xcheck), 0.0, 1.0)
    combined = (
        w.w_source * f_src
        + w.w_impact * f_imp
        + w.w_recency * f_rec
        + w.w_xcheck * fx
    )
    blend_w = _okx_score_blend_weight()
    features_ex: dict[str, Any] = {}
    if (
        okx_daily_return is not None
        and blend_w > 0.0
        and math.isfinite(float(okx_daily_return))
    ):
        dr = float(okx_daily_return)
        # 日涨跌约 ±10% 映射到 [0,1]，0% → 0.5（中性）
        f_okx = _clip(0.5 + dr * 5.0, 0.0, 1.0)
        combined = _clip(combined + blend_w * (f_okx - 0.5), 0.0, 1.0)
        features_ex["f_okx_daily_return"] = round(dr, 6)
        features_ex["f_okx_return_factor"] = round(f_okx, 4)
        features_ex["okx_score_blend_weight"] = round(blend_w, 4)
    score = 100.0 * _clip(combined, 0.0, 1.0)
    features = {
        "f_source": round(f_src, 4),
        "f_impact": round(f_imp, 4),
        "f_recency": round(f_rec, 4),
        "f_xcheck": round(fx, 4),
        "weights": {
            "w_source": round(w.w_source, 4),
            "w_impact": round(w.w_impact, 4),
            "w_recency": round(w.w_recency, 4),
            "w_xcheck": round(w.w_xcheck, 4),
        },
        "recency_half_life_hours": cfg.recency_half_life_hours,
    }
    features.update(features_ex)
    return round(score, 2), features


def _engine_okx_builtin_features_enabled() -> bool:
    v = (os.environ.get("SIGNALX_ENGINE_OKX_FEATURES") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def exchange_okx_feature_bundle(
    ann: ExchangeAnnouncement,
) -> tuple[tuple[FeatureDefinition, ...], dict[str, Any]]:
    """
    可选：拉 OKX 公开 ticker + 日 K，写入与注册表对齐的 ``applied`` 子集及可解释字段。
    默认关闭（``SIGNALX_ENGINE_OKX_FEATURES``），避免 ingest 每条公告都打外网。
    """
    if not _engine_okx_builtin_features_enabled():
        return (), {}
    inst = okx_inst_id_heuristic(ann)
    return fetch_okx_builtin_bundle(inst)


def persist_exchange_engine_signal(
    storage: "Storage",
    ann: ExchangeAnnouncement,
    announcement_id: int,
    exchange_signal_id: int,
    instant_priority_tier: str,
    cfg: EngineConfig | None = None,
    *,
    intelligence_assessment_id: int | None = None,
) -> dict[str, Any] | None:
    """
    Build engine row from exchange facts, insert (or merge within window), return
    small dict for Webhook/API, or None if duplicate signal_key / DB error.
    """
    ec = cfg or load_engine_config()
    kind = event_type_to_engine_kind(ann.event_type)
    key = stable_signal_key(kind, ann.url)
    mkey = engine_merge_key(kind, ann)
    _applied, _okx_extra = exchange_okx_feature_bundle(ann)
    okx_r = _okx_extra.get("feat_return_1bar")
    okx_rf: float | None = None
    if isinstance(okx_r, (int, float)) and math.isfinite(float(okx_r)):
        okx_rf = float(okx_r)
    score, features = compute_exchange_score(ann, ec, okx_daily_return=okx_rf)
    features.update(_okx_extra)
    sev = severity_from_score(score, ec.severities)
    subject = {
        "exchange": ann.exchange,
        "event_type": ann.event_type.value,
        "token": ann.token,
        "symbol": ann.symbol,
        "contract_type": ann.contract_type,
    }
    evidence: list[dict[str, Any]] = [
        {
            "kind": "exchange_announcement",
            "announcement_id": int(announcement_id),
            "exchange_signal_id": int(exchange_signal_id),
            "url": ann.url,
        }
    ]
    features["instant_priority_tier"] = str(instant_priority_tier).strip().upper()[:1]
    features["engine_kind"] = kind
    features.setdefault("merge_count", 1)
    features["feature_provenance"] = signal_feature_provenance(
        pipeline_segment="exchange_engine_v1",
        applied=_applied,
    )

    win = float(ec.merge_window_minutes)
    if win > 0:
        prev = storage.find_mergeable_engine_signal(
            kind=kind, merge_key=mkey, window_minutes=int(win)
        )
        if prev is not None:
            try:
                old_ev = json.loads(prev["evidence_json"] or "[]")
            except json.JSONDecodeError:
                old_ev = []
            if not isinstance(old_ev, list):
                old_ev = []
            merged_ev = old_ev + evidence
            old_score = float(prev.get("score") or 0.0)
            new_score = max(old_score, float(score))
            sev_m = severity_from_score(new_score, ec.severities)
            try:
                old_feat = json.loads(prev.get("features_json") or "{}")
            except json.JSONDecodeError:
                old_feat = {}
            if not isinstance(old_feat, dict):
                old_feat = {}
            merge_n = int(old_feat.get("merge_count", 1)) + 1
            features["merge_count"] = merge_n
            features["merge_score_prev"] = round(old_score, 2)
            features["merge_score_new_event"] = float(score)
            ok = storage.merge_engine_signal_row(
                int(prev["id"]),
                severity_tier=sev_m,
                score=new_score,
                evidence_json=json.dumps(merged_ev, ensure_ascii=False),
                features_json=json.dumps(features, ensure_ascii=False),
                announcement_id=int(announcement_id),
                exchange_signal_id=int(exchange_signal_id),
                url=ann.url,
                intelligence_assessment_id=intelligence_assessment_id,
            )
            if ok:
                eid_m = int(prev["id"])
                row_m = storage.api_get_engine_signal_by_id(eid_m)
                pid = (row_m or {}).get("public_signal_id")
                out_m: dict[str, Any] = {
                    "engine_signal_id": eid_m,
                    "signal_key": str(prev["signal_key"]),
                    "kind": kind,
                    "score": float(new_score),
                    "severity_tier": sev_m,
                    "merged": True,
                }
                if pid:
                    out_m["public_signal_id"] = str(pid)
                return out_m
            return None

    eid = storage.insert_engine_signal(
        signal_key=key,
        kind=kind,
        subject_json=json.dumps(subject, ensure_ascii=False),
        severity_tier=sev,
        score=float(score),
        evidence_json=json.dumps(evidence, ensure_ascii=False),
        features_json=json.dumps(features, ensure_ascii=False),
        announcement_id=int(announcement_id),
        exchange_signal_id=int(exchange_signal_id),
        url=ann.url,
        schema_version=ENGINE_SCHEMA_VERSION,
        merge_key=mkey,
        intelligence_assessment_id=intelligence_assessment_id,
    )
    if eid is None:
        return None
    row_i = storage.api_get_engine_signal_by_id(eid)
    pidi = (row_i or {}).get("public_signal_id")
    out_i: dict[str, Any] = {
        "engine_signal_id": eid,
        "signal_key": key,
        "kind": kind,
        "score": float(score),
        "severity_tier": sev,
        "merged": False,
    }
    if pidi:
        out_i["public_signal_id"] = str(pidi)
    return out_i
