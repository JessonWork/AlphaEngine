"""Deterministic exchange instant priority tiers."""
from core.analysis.signals.event_priority import exchange_instant_priority_tier
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement


def _ann(exchange: str, et: EventType):
    return ExchangeAnnouncement(
        exchange=exchange,
        event_type=et,
        url="https://x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
    )


def test_main_spot_is_s():
    assert exchange_instant_priority_tier(_ann("Binance", EventType.SPOT_LISTING)) == "S"
    assert exchange_instant_priority_tier(_ann("OKX", EventType.SPOT_DELISTING)) == "S"


def test_main_futures_is_a():
    assert exchange_instant_priority_tier(_ann("Bybit", EventType.FUTURES_LISTING)) == "A"


def test_secondary_is_b():
    assert exchange_instant_priority_tier(_ann("Gate.io", EventType.SPOT_LISTING)) == "B"
    assert exchange_instant_priority_tier(_ann("Huobi", EventType.FUTURES_LISTING)) == "B"


def test_unknown_exchange_c():
    assert exchange_instant_priority_tier(_ann("UnknownCEX", EventType.SPOT_LISTING)) == "C"


def test_config_tier_sets():
    from core.foundation.config import _parse_tier_set
    import os

    os.environ.pop("TEST_TIERS", None)
    assert _parse_tier_set("TEST_TIERS", "S") == frozenset({"S"})
