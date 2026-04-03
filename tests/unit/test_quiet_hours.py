from datetime import datetime, timezone

from core.intelligence.delivery.quiet_hours import is_quiet_hours_utc, parse_quiet_hours


def test_parse_quiet_hours():
    assert parse_quiet_hours(None) is None
    assert parse_quiet_hours("") is None
    assert parse_quiet_hours("22-8") == (22, 8)
    assert parse_quiet_hours("9-18") == (9, 18)
    assert parse_quiet_hours("bad") is None
    assert parse_quiet_hours("22-22") is None


def test_quiet_hours_span_midnight():
    tz = "Asia/Shanghai"
    # 2026-03-20 23:00 UTC+8 = 2026-03-20 15:00 UTC
    dt = datetime(2026, 3, 20, 15, 0, 0, tzinfo=timezone.utc)
    assert is_quiet_hours_utc(dt, tz, (22, 8)) is True


def test_quiet_hours_day_window():
    tz = "Asia/Shanghai"
    # 10:00 UTC+8
    dt = datetime(2026, 3, 20, 2, 0, 0, tzinfo=timezone.utc)
    assert is_quiet_hours_utc(dt, tz, (9, 18)) is True
    assert is_quiet_hours_utc(dt, tz, (22, 8)) is False
