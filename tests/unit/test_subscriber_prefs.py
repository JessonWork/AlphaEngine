"""Per-subscriber filter rules."""
from core.intelligence.normalization.models import EventType, ExchangeAnnouncement
from core.analysis.signals import SignalTier
from core.foundation.subscriber_prefs import (
    announcement_allowed,
    announcement_row_allowed,
    chain_tier_instant_allowed,
    digest_chain_tier_allowlist,
    filter_scored_rows_for_digest,
    parse_comma_list,
    parse_settings_json,
)


def test_parse_comma_list():
    assert parse_comma_list("a, b") == ["a", "b"]


def test_announcement_allowed_all_by_default():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.SPOT_LISTING,
        url="https://x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
    )
    assert announcement_allowed(ann, {}) is True


def test_announcement_exchange_filter():
    ann = ExchangeAnnouncement(
        exchange="OKX",
        event_type=EventType.SPOT_LISTING,
        url="https://x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
    )
    assert announcement_allowed(ann, {"exchanges": ["Binance"]}) is False
    assert announcement_allowed(ann, {"exchanges": ["OKX"]}) is True


def test_announcement_event_filter():
    ann = ExchangeAnnouncement(
        exchange="Binance",
        event_type=EventType.FUTURES_LISTING,
        url="https://x",
        published_at="2025-01-01T10:00:00Z",
        raw_title="t",
    )
    st = {"event_types": ["spot_listing"]}
    assert announcement_allowed(ann, st) is False
    assert announcement_allowed(ann, {"event_types": ["futures_listing"]}) is True


def test_chain_free_never_instant():
    assert (
        chain_tier_instant_allowed(
            "free", SignalTier.S, parse_settings_json(None)
        )
        is False
    )


def test_chain_pro_default_sa():
    assert chain_tier_instant_allowed("pro", SignalTier.S, {}) is True
    assert chain_tier_instant_allowed("pro", SignalTier.B, {}) is False


def test_chain_pro_custom_tiers():
    st = {"chain_tiers": ["B", "C"]}
    assert chain_tier_instant_allowed("pro", SignalTier.B, st) is True
    assert chain_tier_instant_allowed("pro", SignalTier.S, st) is False


def test_announcement_row_allowed():
    row = {
        "exchange": "Binance",
        "event_type": "spot_listing",
        "url": "https://a",
        "published_at": "2025-01-01T10:00:00Z",
        "raw_title": "t",
    }
    assert announcement_row_allowed(row, {"exchanges": ["OKX"]}) is False
    assert announcement_row_allowed(row, {}) is True


def test_digest_chain_tier_allowlist_user_overrides_cfg():
    st = {"chain_tiers": ["B"]}
    allow = digest_chain_tier_allowlist(st, ["S", "A"])
    assert allow == frozenset({"B"})


def test_digest_chain_tier_allowlist_falls_back_to_cfg():
    allow = digest_chain_tier_allowlist({}, ["S"])
    assert allow == frozenset({"S"})


def test_filter_scored_rows_for_digest():
    rows = [{"tier": "S"}, {"tier": "B"}]
    got = filter_scored_rows_for_digest(rows, frozenset({"S"}))
    assert len(got) == 1 and got[0]["tier"] == "S"


def test_storage_health_roundtrip(tmp_path, postgres_dsn):
    from core.intelligence.storage import Storage
    
    db = tmp_path / "h.db"
    s = Storage(postgres_dsn)
    s.init_db()
    s.record_fetch_health(
        "Binance", ok=True, items_fetched=12, new_saved=3
    )
    s.record_fetch_health("OKX", ok=False, error="timeout")
    h = s.get_source_health()
    assert "Binance" in h
    assert h["Binance"]["last_items"] == 12
    assert h["Binance"]["last_new"] == 3
    assert "last_run_at" in h["Binance"]
    assert h["OKX"]["last_error"] == "timeout"
    assert "last_run_at" in h["OKX"]
    assert h["OKX"].get("consecutive_failures") == 1
    assert "backoff_until" in h["OKX"]
