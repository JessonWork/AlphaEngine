"""Per-subscriber filters for exchange alerts and chain instant tiers."""
from __future__ import annotations

import json
from typing import Any

from .i18n import normalize_locale
from ..intelligence.normalization.models import EventType, ExchangeAnnouncement
from ..analysis.signals import SignalTier

VALID_EVENT_TYPES = frozenset(e.value for e in EventType)

# Must match pipeline FETCHERS exchange labels
KNOWN_EXCHANGES = frozenset(
    {"Binance", "OKX", "Bybit", "Bitget", "Gate.io", "Huobi"}
)


def parse_settings_json(raw: str | None) -> dict[str, Any]:
    if not raw or not str(raw).strip():
        return {}
    try:
        d = json.loads(raw)
        return d if isinstance(d, dict) else {}
    except json.JSONDecodeError:
        return {}


def serialize_settings(settings: dict[str, Any]) -> str:
    return json.dumps(settings, ensure_ascii=False, separators=(",", ":"))


def user_wants_template_only(settings: dict[str, Any] | None) -> bool:
    """为 True 时跳过 LLM 简报（仍受全局 TELEGRAM_PUSH_STYLE 影响，此处强制模板）。"""
    return bool((settings or {}).get("prefer_template"))


def daily_instant_cap(settings: dict[str, Any] | None) -> int:
    """每日 Telegram 即时上限（UTC 日）；0=不限制。"""
    v = (settings or {}).get("daily_instant_cap")
    if v is None:
        return 0
    try:
        n = int(v)
    except (TypeError, ValueError):
        return 0
    return max(0, min(5000, n))


def digest_length_tier(settings: dict[str, Any] | None) -> str:
    """日报 LLM/正文长度：short | standard | long。"""
    raw = (settings or {}).get("digest_length") or "standard"
    s = str(raw).strip().lower()
    if s in ("short", "standard", "long"):
        return s
    return "standard"


def effective_locale(settings: dict[str, Any] | None, bot_default: str | None) -> str:
    """Per-user locale for templates/LLM; falls back to BOT_LOCALE."""
    st = settings or {}
    raw = st.get("locale")
    if raw is not None and str(raw).strip():
        return normalize_locale(str(raw))
    return normalize_locale(bot_default)


def announcement_allowed(
    ann: ExchangeAnnouncement,
    settings: dict[str, Any],
    *,
    known_exchanges: frozenset[str] = KNOWN_EXCHANGES,
) -> bool:
    ex = settings.get("exchanges")
    if isinstance(ex, list) and len(ex) > 0:
        allow = {str(x).strip() for x in ex if str(x).strip() in known_exchanges}
        if allow and ann.exchange not in allow:
            return False
    et = settings.get("event_types")
    if isinstance(et, list) and len(et) > 0:
        allow_t = {str(x).strip() for x in et if str(x).strip() in VALID_EVENT_TYPES}
        if allow_t and ann.event_type.value not in allow_t:
            return False
    return True


def chain_tier_instant_allowed(
    plan: str,
    tier: SignalTier,
    settings: dict[str, Any],
) -> bool:
    """Pro users may receive instant chain pushes for configured tiers; free never."""
    if (plan or "free").strip().lower() != "pro":
        return False
    tiers = settings.get("chain_tiers")
    if not isinstance(tiers, list) or len(tiers) == 0:
        allowed = frozenset({"S", "A"})
    else:
        allowed = frozenset(str(x).strip().upper() for x in tiers if str(x).strip())
        if not allowed:
            allowed = frozenset({"S", "A"})
    return tier.value.upper() in allowed


def parse_comma_list(arg: str) -> list[str]:
    return [p.strip() for p in arg.split(",") if p.strip()]


def announcement_row_allowed(row: dict, settings: dict[str, Any]) -> bool:
    """DB 行（exchange_announcements）是否对该用户的日报/过滤生效。"""
    try:
        et = EventType(str(row.get("event_type") or ""))
    except ValueError:
        return True
    ann = ExchangeAnnouncement(
        exchange=str(row.get("exchange") or ""),
        event_type=et,
        url=str(row.get("url") or ""),
        published_at=str(row.get("published_at") or ""),
        raw_title=str(row.get("raw_title") or ""),
        token=row.get("token"),
        symbol=row.get("symbol"),
        contract_type=row.get("contract_type"),
        effective_at=row.get("effective_at"),
    )
    return announcement_allowed(ann, settings)


def digest_chain_tier_allowlist(
    settings: dict[str, Any],
    cfg_digest_tiers: list[str],
) -> frozenset[str]:
    """
    日报中链上段的档位集合。
    若用户设置过 chain_tiers（与 /filter_chain 同源），则以其为准；否则用环境 DIGEST_CHAIN_TIERS。
    """
    valid = frozenset({"S", "A", "B", "C"})
    user = settings.get("chain_tiers")
    if isinstance(user, list) and len(user) > 0:
        s = frozenset(str(x).strip().upper() for x in user if str(x).strip())
        s = s & valid
        if s:
            return s
    base = [str(x).strip().upper() for x in cfg_digest_tiers if str(x).strip()]
    s = frozenset(t for t in base if t in valid)
    return s if s else frozenset({"S", "A"})


def filter_scored_rows_for_digest(
    rows: list[dict], tier_allow: frozenset[str]
) -> list[dict]:
    out: list[dict] = []
    for r in rows:
        t = str(r.get("tier") or "").strip().upper()
        if t in tier_allow:
            out.append(r)
    return out
