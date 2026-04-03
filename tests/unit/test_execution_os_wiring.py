"""Execution OS 分层模块可导入性与最小编排冒烟。"""
from __future__ import annotations

from core.decision import assemble_decision_context, listing_intent_from_signal
from core.domain import ActionableSignalView, RiskDecision
from core.execution.planning import build_execution_plan
from core.fabric import fact_envelope_from_exchange_announcement
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.learning import LearningSample, record_closed_loop_sample
from core.post_trade import attribut_bucket, summarize_execution_quality
from core.risk.gates import evaluate_strategy_intent


def test_fact_envelope_and_risk_plan_roundtrip():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://example.com/a",
        published_at="2026-04-02T10:00:00Z",
        raw_title="List XYZ",
        symbol="XYZUSDT",
    )
    fe = fact_envelope_from_exchange_announcement(ann)
    assert fe.fact_type == "exchange_announcement"
    assert "XYZ" in (fe.entities.get("symbol") or "")

    sig = ActionableSignalView(
        signal_id="s1",
        asset="XYZUSDT",
        direction="long",
        strength=0.8,
        confidence=0.7,
        urgency="high",
        valid_window_sec=300,
    )
    ctx = assemble_decision_context(opportunity_ref=fe.fact_id, cfg={})
    spec = listing_intent_from_signal(sig, ctx, venue="binance")
    verdict = evaluate_strategy_intent(spec, ctx)
    assert verdict.decision in (RiskDecision.APPROVE, RiskDecision.AMEND)
    plan = build_execution_plan(spec, verdict, primary_venue="binance")
    assert plan is not None
    assert plan.execution_style
    sample = LearningSample(
        fact_refs=[fe.fact_id],
        signal_snapshot={"signal_id": sig.signal_id},
        intent_snapshot={"intent_id": spec.intent_id},
        risk_verdict={"decision": verdict.decision.value},
        execution_plan_id=plan.execution_plan_id,
        outcome=summarize_execution_quality(
            fill_ratio=0.95, slippage_bps=12.0, latency_ms=80.0
        ),
    )
    blob = record_closed_loop_sample(sample)
    assert blob["execution_plan_id"] == plan.execution_plan_id
    assert attribut_bucket(signal_correct=None, strategy_fit=None, execution_drag=False, risk_saved=False) == "unknown_or_mixed"
