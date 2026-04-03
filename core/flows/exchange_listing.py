"""
交易所上新链路编排：Fabric 事实包 + 既有价值流 + 可选阶段审计。

保留与 `run_exchange_listing_phases` 相同副作用；额外产出领域对象便于后续服务化拆分。
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..domain import ActionableSignalView, FactEnvelope
from ..fabric import fact_envelope_from_exchange_announcement
from ..intelligence.assessment.view_map import (
    actionable_signal_view_from_exchange_listing,
)
from ..foundation.value_flow import (
    ExchangeListingFlowResult,
    run_exchange_listing_phases,
)
from ..platform.audit import PhaseAuditBuffer

if TYPE_CHECKING:
    from ..intelligence.normalization.models import ExchangeAnnouncement
    from ..intelligence.storage import Storage


def run_exchange_listing_os_flow(
    storage: "Storage",
    ann: "ExchangeAnnouncement",
    announcement_id: int,
    cfg: dict[str, Any],
    *,
    instant: bool,
    audit: PhaseAuditBuffer | None = None,
) -> tuple[ExchangeListingFlowResult, FactEnvelope, ActionableSignalView | None]:
    fact = fact_envelope_from_exchange_announcement(
        ann, storage_fact_key=f"announcement:{announcement_id}"
    )
    if audit:
        audit.record("fabric", "fact_envelope_built", fact_id=fact.fact_id)

    flow = run_exchange_listing_phases(
        storage,
        ann,
        announcement_id,
        cfg,
        instant=instant,
        fact_envelope=fact,
    )

    if audit:
        audit.record(
            "signal",
            "exchange_engine_and_fusion",
            announcement_id=announcement_id,
            signal_id=flow.exchange_signal_id,
            tier=flow.priority_tier,
        )
        audit.record(
            "risk_outlook",
            "delivery_outlook_built",
            instant_eligible=flow.delivery_risk.tier_eligible_for_instant,
        )
        audit.record(
            "execution_outlook",
            "execution_path_outlook",
            auto_submit=flow.execution_outlook.auto_submit_from_pipeline,
        )

    sig_view: ActionableSignalView | None = None
    if flow.engine_block:
        assess_row: dict | None = None
        if flow.intelligence_assessment_id is not None:
            assess_row = storage.get_intelligence_assessment_by_id(
                flow.intelligence_assessment_id
            )
        conf_v: float | None = None
        if assess_row is not None and assess_row.get("confidence") is not None:
            conf_v = float(assess_row["confidence"])
        sig_view = actionable_signal_view_from_exchange_listing(
            exchange_signal_id=flow.exchange_signal_id,
            ann=ann,
            engine_block=flow.engine_block,
            fusion_block=flow.fusion_block,
            priority_tier=flow.priority_tier,
            intelligence_assessment_id=flow.intelligence_assessment_id,
            assessment_confidence=conf_v,
        )
        if audit:
            audit.record("signal_layer", "actionable_signal_view", signal_id=sig_view.signal_id)

    return flow, fact, sig_view
