"""定时日报：合并交易所公告 + 链上评分摘要。"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .bot import NotificationBot
from ...foundation.i18n import format_daily_digest
from ..storage import Storage
from harness.runtime.agent.llm_briefing import build_digest_briefing
from ...foundation.subscriber_prefs import (
    announcement_row_allowed,
    digest_chain_tier_allowlist,
    digest_length_tier,
    effective_locale,
    filter_scored_rows_for_digest,
)

logger = logging.getLogger(__name__)


def _digest_idempotency_key(cfg_tz: str) -> tuple[str, str]:
    """返回 (时区标签, ingest_runs 用 idempotency_key)。"""
    try:
        tz_idem = ZoneInfo(cfg_tz)
        label = cfg_tz
    except ZoneInfoNotFoundError:
        tz_idem = timezone.utc
        label = "UTC"
        logger.warning(
            "Digest idempotency: invalid DIGEST_TIMEZONE=%r, using UTC label",
            cfg_tz,
        )
    return label, f"{label}:{datetime.now(tz_idem).date().isoformat()}"


def _fmt_since_meta(raw: str | None) -> datetime | None:
    if not raw:
        return None
    s = str(raw).strip()
    try:
        dt = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def digest_since_utc(storage: Storage, timezone_name: str) -> datetime:
    """
    日报统计起点：上一次成功发送日报的 UTC 时间；若无则取「当前本地日历日 0:00」对应的 UTC。
    """
    prev = _fmt_since_meta(storage.get_bot_meta("last_digest_at"))
    if prev:
        return prev
    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        logger.warning("Invalid DIGEST_TIMEZONE=%s, using UTC", timezone_name)
        tz = timezone.utc
    local_now = datetime.now(tz)
    start_local = local_now.replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return start_local.astimezone(timezone.utc)


def chunk_telegram_text(text: str, limit: int = 3900) -> list[str]:
    """切分为 Telegram 单条上限内的片段。"""
    if not text:
        return []
    return [text[i : i + limit] for i in range(0, len(text), limit)]


async def run_daily_digest(storage: Storage, bot: NotificationBot, cfg: dict) -> None:
    """在调度器中调用：向所有订阅者发送日报。"""
    subs = bot.get_subscribers()
    if not subs:
        logger.info("Daily digest: no subscribers, skip")
        return

    tz_name = cfg.get("digest_timezone", "Asia/Shanghai")
    if cfg.get("digest_idempotency", True):
        _, idem_key = _digest_idempotency_key(tz_name)
        storage.init_signals_db()
        if storage.ingest_has_succeeded("digest_telegram", idem_key):
            logger.info(
                "Daily digest already succeeded for %s (D-01 idempotency), skip",
                idem_key,
            )
            return

    since = digest_since_utc(storage, tz_name)
    now = datetime.now(timezone.utc)

    anns = storage.list_announcements_after(since)
    cfg_digest_tiers = cfg.get("digest_chain_tiers") or ["S", "A"]
    sigs_all = storage.list_scored_signals_after(since, [])

    ok_any = False
    for sub in subs:
        st = sub.get("settings") or {}
        anns_f = [r for r in anns if announcement_row_allowed(r, st)]
        tier_allow = digest_chain_tier_allowlist(st, list(cfg_digest_tiers))
        sigs_f = filter_scored_rows_for_digest(sigs_all, tier_allow)
        loc = effective_locale(st, cfg.get("bot_locale", "zh"))
        body = format_daily_digest(
            anns_f,
            sigs_f,
            period_start=since,
            period_end=now,
            timezone_name=tz_name,
            max_exch=cfg.get("digest_max_exchange", 40),
            max_chain=cfg.get("digest_max_chain", 25),
            locale=loc,
        )
        brief = await build_digest_briefing(
            body,
            locale=loc,
            cfg=cfg,
            digest_length=digest_length_tier(st),
        )
        if brief:
            body = brief
        try:
            for part in chunk_telegram_text(body):
                await bot.send_plain_text(sub["chat_id"], part)
            ok_any = True
        except Exception:
            logger.exception(
                "Daily digest failed for chat_id=%s", sub["chat_id"]
            )

    if ok_any:
        storage.set_bot_meta(
            "last_digest_at",
            now.strftime("%Y-%m-%d %H:%M:%S"),
        )
        if cfg.get("digest_idempotency", True):
            _, idem_key_ok = _digest_idempotency_key(tz_name)
            storage.ingest_mark_success("digest_telegram", idem_key_ok)

    logger.info(
        "Daily digest finished: ok=%s subs=%d announcements=%d signals(raw)=%d",
        ok_any,
        len(subs),
        len(anns),
        len(sigs_all),
    )
