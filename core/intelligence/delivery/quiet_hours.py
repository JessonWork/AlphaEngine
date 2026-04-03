"""Optional local-time quiet window: skip instant Telegram (still save/webhook)."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def parse_quiet_hours(raw: str | None) -> tuple[int, int] | None:
    """
    Parse '22-8' → (22, 8): quiet from 22:00 inclusive to 08:00 exclusive next day.
    Returns None if disabled or invalid.
    """
    if not raw or not str(raw).strip():
        return None
    parts = str(raw).strip().split("-", 1)
    if len(parts) != 2:
        return None
    try:
        a, b = int(parts[0].strip()), int(parts[1].strip())
    except ValueError:
        return None
    if not (0 <= a <= 23 and 0 <= b <= 23):
        return None
    if a == b:
        return None
    return a, b


def is_quiet_hours_utc(now_utc: datetime, tz_name: str, quiet: tuple[int, int]) -> bool:
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
    local = now_utc.astimezone(tz)
    h = local.hour
    start_h, end_h = quiet
    if start_h > end_h:
        return h >= start_h or h < end_h
    return start_h <= h < end_h
