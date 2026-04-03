"""002 I²S：PostgreSQL 上情报评估、公开摘要与融合行 FK 的集成校验。

前置：``ALPHAENGINE_TEST_DATABASE_URL`` 或 ``DATABASE_URL``（``postgresql://``）。
与 ``tests/conftest.py`` 的 ``storage`` fixture 一致；无 DSN 时跳过。
"""
from __future__ import annotations

import pytest

from core.analysis.signals.scoring import ChainSignal, ScoredSignal, SignalTier
from core.foundation.value_flow import run_exchange_listing_phases
from core.intelligence.assessment.public_summary import (
    intelligence_summary_dict_from_assessment_row,
)
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.intelligence.storage import Storage

pytestmark = pytest.mark.postgres


def test_pg_public_summary_matches_intelligence_row(storage: Storage):
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://pg-i2s.example/intel-summary",
        published_at="2026-04-02T10:00:00Z",
        raw_title="List PGINT",
        token="PGINT",
    )
    aid = storage.save_announcement(ann)
    assert aid is not None
    flow = run_exchange_listing_phases(
        storage, ann, aid, {"i2s_enabled": True}, instant=False
    )
    assert flow.intelligence_assessment_id is not None
    row = storage.get_intelligence_assessment_by_id(
        int(flow.intelligence_assessment_id)
    )
    assert row is not None
    summary = intelligence_summary_dict_from_assessment_row(row)
    assert summary["intelligence_assessment_id"] == int(flow.intelligence_assessment_id)
    assert summary["source_agreement"]
    assert "confidence" in summary
    assert 0.0 <= float(summary["confidence"]) <= 1.0
    assert isinstance(summary.get("fact_refs"), list)


def test_pg_fusion_row_inherits_listing_intelligence_assessment_id(storage: Storage):
    """时间窗内已有链上快照时，listing + I2S 触发 fusion，融合行携带 listing 评估 id。"""
    cs = ChainSignal(
        token_address="0xpgfusion", chain="ETH", symbol="PGFUS", volume_24h_usd=100.0
    )
    ch = ScoredSignal(
        token_address="0xpgfusion",
        chain="ETH",
        symbol="PGFUS",
        chain_signal=cs,
        tier=SignalTier.B,
        total_score=40.0,
        chain_score=30.0,
        x_score=5.0,
        exchange_score=5.0,
        dex_url="https://dex.example/pg",
        scored_at="2026-04-02T11:00:00Z",
    )
    storage.save_scored_signal(ch)
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://pg-i2s.example/fusion-list",
        published_at="2026-04-02T12:00:00Z",
        raw_title="list PGFUS",
        token="PGFUS",
    )
    aid = storage.save_announcement(ann)
    assert aid is not None
    flow = run_exchange_listing_phases(
        storage, ann, aid, {"i2s_enabled": True}, instant=False
    )
    assert flow.intelligence_assessment_id is not None
    assert flow.fusion_block is not None, "fusion 需在默认 EngineConfig 下与链上快照对齐"
    assert int(flow.fusion_block["intelligence_assessment_id"]) == int(
        flow.intelligence_assessment_id
    )
    fused_id = int(flow.fusion_block["engine_signal_id"])
    fused = storage.api_get_engine_signal_by_id(fused_id)
    assert fused is not None
    assert int(fused["intelligence_assessment_id"]) == int(
        flow.intelligence_assessment_id
    )
