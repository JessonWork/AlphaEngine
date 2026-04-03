"""
PRD 价值流编排：情报 → 分析 → 风控 outlook → 执行 outlook。

编排入口推荐 ``core.flows.exchange_listing.run_exchange_listing_os_flow``（额外产出 Fabric 事实包与可选阶段审计）；
本模块函子仍是最小阶段实现，供编排层与其它调用方复用。

- **情报**：解析与入库由 ingestion 管道完成；本模块从「已入库的公告行」继续。
- **分析**：交易所引擎分、链上评分落库、listing fusion（既有 M-SIG / 引擎逻辑）。
- **风控**：投递侧档位/模式/订阅意愿的 **outlook**（具体静默窗与 cap 仍在投递循环内执行）；
  执行侧 **禁止** 由采集管道自动报单（``ExecutionPathOutlook.auto_submit_from_pipeline`` 恒 False）。
- **执行**：仅 ``/v1/execution/intents`` 状态机 + 审计；实盘由 ``live_trading_allowed()`` 闩锁。

实现上保持与原有 ``pipeline`` 行为等价，仅收束阶段边界便于后续加规则与观测。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, TYPE_CHECKING

from ..analysis.signals.scoring import ScoredSignal, SignalTier
from ..analysis.signals.engine import persist_exchange_engine_signal
from ..domain.facts import FactEnvelope
from ..analysis.signals.event_priority import exchange_instant_priority_tier
from ..analysis.signals.fusion import try_fusion_after_chain, try_fusion_after_exchange
from ..risk.validators.delivery_outlook import (
    ExchangeDeliveryRiskOutlook,
    ExecutionPathOutlook,
    build_chain_delivery_risk_outlook,
    build_exchange_delivery_risk_outlook,
    build_execution_path_outlook,
)

if TYPE_CHECKING:
    from ..intelligence.normalization.models import ExchangeAnnouncement
    from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExchangeListingFlowResult:
    announcement_id: int
    exchange_signal_id: int
    priority_tier: str
    engine_block: dict[str, Any] | None
    fusion_block: dict[str, Any] | None
    delivery_risk: ExchangeDeliveryRiskOutlook
    execution_outlook: ExecutionPathOutlook
    intelligence_assessment_id: int | None = None


def run_exchange_listing_phases(
    storage: "Storage",
    ann: "ExchangeAnnouncement",
    announcement_id: int,
    cfg: dict,
    *,
    instant: bool,
    fact_envelope: FactEnvelope | None = None,
) -> ExchangeListingFlowResult:
    """分析 + fusion + 风控/执行 outlook；不改变入库事实。"""
    i2s_id: int | None = None
    if cfg.get("i2s_enabled"):
        try:
            from ..intelligence.assessment.builder import (
                build_exchange_listing_assessment,
            )

            assessment = build_exchange_listing_assessment(
                storage,
                ann,
                announcement_id,
                fact_envelope=fact_envelope,
            )
            i2s_id = storage.save_intelligence_assessment(assessment).assessment_id
            logger.info(
                "i2s: saved intelligence_assessment id=%s announcement_id=%s",
                i2s_id,
                announcement_id,
            )
        except Exception:
            logger.exception(
                "i2s: save_intelligence_assessment failed ann_id=%s",
                announcement_id,
            )
            i2s_id = None

    ex_tier = exchange_instant_priority_tier(ann)
    sig_id = storage.record_exchange_signal(announcement_id, ex_tier, ann)
    eng_block = persist_exchange_engine_signal(
        storage,
        ann,
        announcement_id,
        sig_id,
        ex_tier,
        intelligence_assessment_id=i2s_id,
    )
    fusion: dict[str, Any] | None = None
    if eng_block:
        fusion = try_fusion_after_exchange(
            storage, engine_block=eng_block, ann=ann
        )
    delivery = build_exchange_delivery_risk_outlook(cfg, ex_tier, instant=instant)
    exec_o = build_execution_path_outlook()
    return ExchangeListingFlowResult(
        announcement_id=announcement_id,
        exchange_signal_id=sig_id,
        priority_tier=ex_tier,
        engine_block=eng_block,
        fusion_block=fusion,
        delivery_risk=delivery,
        execution_outlook=exec_o,
        intelligence_assessment_id=i2s_id,
    )


@dataclass(frozen=True)
class ChainListingAnalysisResult:
    scored_row_id: int | None
    fusion_block: dict[str, Any] | None
    intelligence_assessment_id: int | None = None


def run_chain_listing_analysis_phases(
    storage: "Storage",
    signal: ScoredSignal,
    cfg: dict | None = None,
) -> ChainListingAnalysisResult:
    """链上：评分落库 + 可选 I2S 情报 + fusion（情报采集与打分已在循环外完成）。"""
    scored_row_id = storage.save_scored_signal(signal)
    i2s_id: int | None = None
    if cfg and cfg.get("i2s_enabled") and scored_row_id is not None:
        try:
            from ..intelligence.assessment.builder import (
                build_chain_pool_assessment,
                chain_ingest_source_degraded,
            )

            assessment = build_chain_pool_assessment(
                scored_signal_id=scored_row_id,
                symbol=signal.symbol or "",
                chain=signal.chain or "",
                token_address=signal.token_address or "",
                source_degraded=chain_ingest_source_degraded(storage),
                storage=storage,
                chain_signal=signal.chain_signal,
                on_main_exchanges=signal.on_main_exchanges,
                on_secondary_exchanges=signal.on_secondary_exchanges,
            )
            i2s_id = storage.save_intelligence_assessment(assessment).assessment_id
            storage.update_scored_signal_intelligence_assessment_id(
                scored_row_id, i2s_id
            )
            logger.info(
                "i2s: saved intelligence_assessment id=%s scored_signal_id=%s",
                i2s_id,
                scored_row_id,
            )
        except Exception:
            logger.exception(
                "i2s chain: save_intelligence_assessment failed scored_id=%s",
                scored_row_id,
            )
            i2s_id = None

    fusion: dict[str, Any] | None = None
    if scored_row_id is not None:
        fusion = try_fusion_after_chain(
            storage,
            scored_signal_id=scored_row_id,
            symbol=signal.symbol,
            chain_tier=signal.tier.value,
        )
    return ChainListingAnalysisResult(
        scored_row_id=scored_row_id,
        fusion_block=fusion,
        intelligence_assessment_id=i2s_id,
    )


def chain_delivery_risk(
    cfg: dict,
    tier: SignalTier,
    *,
    instant_chain: bool,
    chain_subs: list,
):
    """链上投递风控 outlook（包装 ``build_chain_delivery_risk_outlook``）。"""
    return build_chain_delivery_risk_outlook(
        cfg,
        tier,
        instant_chain=instant_chain,
        chain_subs=chain_subs,
    )
