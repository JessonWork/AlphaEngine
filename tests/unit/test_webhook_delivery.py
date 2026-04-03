"""Outbound webhook payloads and delivery."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.analysis.signals import ChainSignal, ScoredSignal, SignalTier, XSignal
from core.intelligence.delivery.webhook_delivery import (
    deliver_webhook,
    engine_fusion_payload,
    exchange_announcement_payload,
    scored_signal_payload,
)


def test_exchange_payload_shape():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="List ZZZ",
        token="ZZZ",
    )
    p = exchange_announcement_payload(
        ann,
        engine_signal={
            "engine_signal_id": 3,
            "kind": "EXCHANGE_LISTING",
            "score": 71.2,
            "severity_tier": "S",
            "signal_key": "abc",
            "public_signal_id": "01ARZ3NDEKTSV4RRFFQ69G5FAV",
        },
    )
    assert p["schema_version"] == 1
    assert p["kind"] == "exchange_announcement"
    assert p["exchange"] == "Binance"
    assert p["event_type"] == "spot_listing"
    assert p["token"] == "ZZZ"
    assert p["engine_signal"]["engine_signal_id"] == 3
    assert p["public_signal_id"] == "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    assert "intelligence_summary" not in p

    intel = {
        "intelligence_assessment_id": 12,
        "source_agreement": "single_source",
        "confidence": 0.61,
        "fact_refs": ["announcement:1"],
    }
    p2 = exchange_announcement_payload(ann, intelligence_summary=intel)
    assert p2["intelligence_summary"] == intel


def test_engine_fusion_payload_shape():
    p = engine_fusion_payload(
        {
            "engine_signal_id": 9,
            "signal_key": "ab",
            "kind": "FUSED_LISTING_ONCHAIN",
            "score": 88.0,
            "severity_tier": "S",
            "symbol": "PEPE",
            "exchange_listing_engine_id": 3,
            "scored_signal_id": 7,
            "public_signal_id": "01BYJZJXE5TMZ6QXSTE5YGFKS8",
        }
    )
    assert p["schema_version"] == 1
    assert p["kind"] == "engine_fusion"
    assert p["fusion_kind"] == "FUSED_LISTING_ONCHAIN"
    assert p["scored_signal_id"] == 7
    assert p["public_signal_id"] == "01BYJZJXE5TMZ6QXSTE5YGFKS8"
    assert "intelligence_summary" not in p

    intel = {
        "intelligence_assessment_id": 3,
        "source_agreement": "single_source",
        "confidence": 0.7,
        "fact_refs": ["announcement:1"],
    }
    p2 = engine_fusion_payload(
        {
            "engine_signal_id": 9,
            "signal_key": "ab",
            "kind": "FUSED_LISTING_ONCHAIN",
            "score": 88.0,
            "severity_tier": "S",
            "symbol": "PEPE",
            "exchange_listing_engine_id": 3,
            "scored_signal_id": 7,
        },
        intelligence_summary=intel,
    )
    assert p2["intelligence_summary"] == intel


def test_chain_payload_shape():
    cs = ChainSignal(token_address="0xabc", chain="ETH", symbol="TK", volume_24h_usd=1000.0)
    sig = ScoredSignal(
        token_address="0xabc",
        chain="ETH",
        symbol="TK",
        chain_signal=cs,
        x_signal=XSignal(token_symbol="TK", kol_mention_count=2),
        tier=SignalTier.S,
        total_score=80.0,
        chain_score=50.0,
        x_score=20.0,
        exchange_score=10.0,
        dex_url="https://gt/…",
        scored_at="2026-01-01T00:00:00Z",
    )
    p = scored_signal_payload(sig)
    assert p["kind"] == "chain_signal"
    assert p["tier"] == "S"
    assert p["chain_signal"]["dex"] is None
    assert p["x_signal"]["kol_mention_count"] == 2
    assert "signal_id" not in p

    p2 = scored_signal_payload(sig, signal_id=42, scored_signal_id=7)
    assert p2["signal_id"] == 42
    assert p2["scored_signal_id"] == 7

    p3 = scored_signal_payload(
        sig,
        signal_id=1,
        scored_signal_id=2,
        public_signal_id="01BYJZJXE5TMZ6QXSTE5YGFKS9",
        chain_public_signal_id="01BYJZJXE5TMZ6QXSTE5YGFKT0",
    )
    assert p3["public_signal_id"] == "01BYJZJXE5TMZ6QXSTE5YGFKS9"
    assert p3["chain_public_signal_id"] == "01BYJZJXE5TMZ6QXSTE5YGFKT0"

    intel = {
        "intelligence_assessment_id": 9,
        "source_agreement": "single_source",
        "confidence": 0.5,
        "fact_refs": ["scored_signal:1"],
    }
    p4 = scored_signal_payload(sig, intelligence_summary=intel)
    assert p4["intelligence_summary"] == intel


@pytest.mark.asyncio
async def test_deliver_webhook_posts_json_and_hmac():
    captured = {}

    class Resp:
        status_code = 200

        def raise_for_status(self):
            return None

    async def fake_post(url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs.get("headers", {})
        captured["content"] = kwargs.get("content")
        return Resp()

    with patch("core.intelligence.delivery.webhook_delivery.httpx.AsyncClient") as m_client:
        inst = MagicMock()
        inst.post = AsyncMock(side_effect=fake_post)
        inst.__aenter__ = AsyncMock(return_value=inst)
        inst.__aexit__ = AsyncMock(return_value=None)
        m_client.return_value = inst

        await deliver_webhook(
            "https://hook.example/h",
            {"kind": "exchange_announcement", "x": 1},
            secret="s3cr3t",
            timeout=5.0,
        )

    assert captured["url"] == "https://hook.example/h"
    assert captured["headers"]["Content-Type"].startswith("application/json")
    sig = captured["headers"].get("X-AlphaEngine-Signature", "")
    assert sig.startswith("sha256=")
    assert len(sig) > len("sha256=") + 8
