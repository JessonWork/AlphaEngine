"""Telegram channel: subscriber delivery, preferences, and optional LLM chat (one of several AlphaEngine surfaces; see PRD M-DEL)."""
import logging
import os
from html import escape
from datetime import datetime, timezone
from typing import Optional

from telegram import Bot, Update
from telegram.constants import ChatAction, ChatType
from telegram.error import Conflict, TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

logger = logging.getLogger(__name__)

# /feedback 可选首词分类（业务闭环 · 最小 SLI）
_FEEDBACK_TAGS = frozenset(
    {"miss_exchange", "wrong_push", "link_broken", "suggestion", "other"}
)

from ...support.app_background import shutdown_background_tasks
from ...foundation.config import get_config
from ...payments.crypto_wallet import normalize_eth_address
from ...foundation.i18n import (
    format_chain_signal_alert,
    format_exchange_alert,
    format_recent_list_digest,
    format_status_text,
    normalize_locale,
    t,
)
from ..normalization.models import EventType, ExchangeAnnouncement
from ..storage import Storage
from harness.runtime.agent.llm_chat_session import (
    clear_llm_transcript,
    get_llm_transcript,
    set_llm_transcript,
)
from harness.runtime.agent.research_agent import research_agent_available, run_research_agent
from ...foundation.subscriber_prefs import (
    KNOWN_EXCHANGES,
    VALID_EVENT_TYPES,
    daily_instant_cap,
    digest_length_tier,
    effective_locale,
    parse_comma_list,
)


def _telegram_http_request() -> HTTPXRequest:
    """
    httpx 默认 trust_env=True，会走 HTTP_PROXY/HTTPS_PROXY。
    若代理对 Telegram 不可用，可出现 RemoteProtocolError；设 TELEGRAM_HTTPX_TRUST_ENV=0 直连 API。
    """
    trust = (os.environ.get("TELEGRAM_HTTPX_TRUST_ENV") or "1").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    return HTTPXRequest(httpx_kwargs={"trust_env": trust})


class NotificationBot:
    """Telegram bot: subscription lifecycle, alert/digest delivery, and research chat hooks."""

    def __init__(self, token: str, storage: Storage, locale: str | None = None):
        self.token = token
        self.storage = storage
        self.locale = normalize_locale(locale)
        self.storage.ensure_subscribers_table()

    def add_subscriber(self, chat_id: int, plan: str = "free") -> bool:
        self.storage.subscriber_add_if_missing(chat_id, default_plan=plan)
        return True

    def remove_subscriber(self, chat_id: int) -> bool:
        self.storage.subscriber_remove(chat_id)
        return True

    def get_subscribers(self, plan: Optional[str] = None) -> list:
        return self.storage.list_subscribers(plan)

    def is_subscribed(self, chat_id: int) -> bool:
        return self.storage.subscriber_is_subscribed(chat_id)

    def format_recent_digest(self, rows: list, limit: int = 8) -> str:
        """Compact multi-line digest for DB rows from get_recent (dict-like)."""
        return format_recent_list_digest(rows, limit, self.locale)

    def format_alert(
        self,
        ann: ExchangeAnnouncement,
        *,
        priority_tier: str | None = None,
    ) -> str:
        """Format alert by event type: spot/futures listing/delisting."""
        return format_exchange_alert(
            ann, self.locale, priority_tier=priority_tier
        )

    async def send_alert(
        self,
        chat_id: int,
        ann: ExchangeAnnouncement,
        *,
        priority_tier: str | None = None,
    ):
        # 必须用独立 Bot 发消息，勿再建 Application + initialize，否则会与 run_polling 争抢 getUpdates
        bot = Bot(self.token, request=_telegram_http_request())
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=self.format_alert(ann, priority_tier=priority_tier),
            )
        finally:
            await bot.shutdown()

    def format_signal_alert(self, signal: "ScoredSignal") -> str:
        """Format Phase 2 ScoredSignal for Telegram push."""
        return format_chain_signal_alert(signal, self.locale)

    async def send_signal_alert(self, chat_id: int, signal: "ScoredSignal"):
        """Send ScoredSignal alert to a subscriber."""
        bot = Bot(self.token, request=_telegram_http_request())
        try:
            await bot.send_message(
                chat_id=chat_id, text=self.format_signal_alert(signal)
            )
        finally:
            await bot.shutdown()

    async def send_plain_text(self, chat_id: int, text: str):
        """Arbitrary text (e.g. daily digest); same HTTP stack as send_alert."""
        bot = Bot(self.token, request=_telegram_http_request())
        try:
            await bot.send_message(chat_id=chat_id, text=text)
        finally:
            await bot.shutdown()

    @staticmethod
    async def _post_init_delete_webhook(application: Application) -> None:
        """Webhook 与 getUpdates 互斥；若曾配置 Webhook 会导致 Conflict。"""
        await application.bot.delete_webhook(drop_pending_updates=True)
        try:
            info = await application.bot.get_webhook_info()
            logger.info("Webhook cleared (url=%s)", info.url or "none")
        except Exception:
            pass

    @staticmethod
    async def _on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        err = context.error
        if isinstance(err, Conflict):
            logger.error(
                "Telegram Conflict: 同一 Bot 仅允许一处 getUpdates。"
                "请关闭其它终端的 AlphaEngine、等待约 30 秒后重试，并确认未在其它服务器用同一 TOKEN 轮询。"
            )
        logger.error("Update %s failed: %s", update, err, exc_info=err)

    def run_polling(self):
        req = _telegram_http_request()
        poll_req = _telegram_http_request()

        async def post_init_chain(application: Application):
            await NotificationBot._post_init_delete_webhook(application)
            from ...payments.eth_payment_watch import start_eth_payment_watcher
            from ...payments.okx_payment_watch import start_okx_deposit_watcher

            _cfg = get_config()
            start_eth_payment_watcher(application, self.storage, _cfg)
            start_okx_deposit_watcher(application, self.storage, _cfg)

        app = (
            Application.builder()
            .token(self.token)
            .request(req)
            .get_updates_request(poll_req)
            .post_init(post_init_chain)
            .post_shutdown(shutdown_background_tasks)
            .build()
        )

        async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
            chat_id = update.effective_chat.id
            already = self.is_subscribed(chat_id)
            self.add_subscriber(chat_id)
            if already:
                await update.message.reply_text(t(self.locale, "cmd_start_already"))
                return
            await update.message.reply_text(t(self.locale, "cmd_start_welcome"))
            recent = self.storage.get_recent(15)
            if recent:
                digest = self.format_recent_digest(recent, limit=8)
                if len(digest) > 4000:
                    digest = digest[:3996] + "…"
                await update.message.reply_text(digest)

        async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
            chat_id = update.effective_chat.id
            self.remove_subscriber(chat_id)
            await update.message.reply_text(t(self.locale, "cmd_stop"))

        async def recent(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not self.is_subscribed(update.effective_chat.id):
                await update.message.reply_text(t(self.locale, "cmd_recent_need_start"))
                return
            rows = self.storage.get_recent(15)
            if not rows:
                await update.message.reply_text(t(self.locale, "cmd_recent_empty"))
                return
            digest = self.format_recent_digest(rows, limit=8)
            if len(digest) > 4000:
                digest = digest[:3996] + "…"
            await update.message.reply_text(digest)

        async def test_push(update: Update, context: ContextTypes.DEFAULT_TYPE):
            """发一条与交易所告警相同路径的测试消息（不写入数据库）。"""
            chat_id = update.effective_chat.id
            if not self.is_subscribed(chat_id):
                await update.message.reply_text(t(self.locale, "cmd_test_need_start"))
                return
            ann = ExchangeAnnouncement(
                exchange="AlphaEngine (test)",
                event_type=EventType.SPOT_LISTING,
                url="https://alphaengine.local/test-push",
                published_at=datetime.now(timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                raw_title="AlphaEngine connectivity test — ignore",
                token="TEST",
            )
            try:
                from ...foundation.config import get_config
                from harness.runtime.agent.llm_briefing import build_exchange_briefing

                _cfg = get_config()
                _msg = await build_exchange_briefing(
                    ann, priority_tier="S", locale=self.locale, cfg=_cfg
                )
                if _msg:
                    await self.send_plain_text(chat_id, _msg)
                else:
                    await self.send_alert(chat_id, ann, priority_tier="S")
            except TelegramError as e:
                logger.warning("Test push TelegramError: %s", e)
                await update.message.reply_text(
                    f"Telegram: {e}\n{t(self.locale, 'cmd_test_fail_tg_hint')}"
                )
                return
            except Exception as e:
                logger.exception("Test push failed")
                await update.message.reply_text(
                    f"{type(e).__name__}: {e}"
                )
                return
            await update.message.reply_text(t(self.locale, "cmd_test_ok"))

        def _filters_lines(st: dict) -> str:
            parts = []
            loc = st.get("locale")
            if loc is not None and str(loc).strip():
                parts.append(f"locale: {normalize_locale(str(loc))}")
            ex = st.get("exchanges")
            if isinstance(ex, list) and ex:
                parts.append(f"exchanges: {', '.join(ex)}")
            et = st.get("event_types")
            if isinstance(et, list) and et:
                parts.append(f"event_types: {', '.join(et)}")
            ct = st.get("chain_tiers")
            if isinstance(ct, list) and ct:
                parts.append(f"chain_tiers (pro): {', '.join(ct)}")
            cap_v = daily_instant_cap(st)
            if cap_v > 0:
                parts.append(f"daily_instant_cap: {cap_v}")
            if st.get("prefer_template"):
                parts.append("brief: template_only")
            dlt = digest_length_tier(st)
            if dlt != "standard":
                parts.append(f"digest_length: {dlt}")
            if not parts:
                return t(self.locale, "cmd_settings_filters_empty")
            return "\n".join(parts)

        async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            await update.message.reply_text(t(self.locale, "cmd_help"))

        async def upgrade_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            """付费升 Pro：合并步骤说明，降低用户心智负担。"""
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_upgrade_need_start")
                )
                return
            await update.message.reply_text(
                t(self.locale, "cmd_upgrade"),
                parse_mode="Markdown",
            )

        async def pay_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            """USDT 收款说明（加密订阅；支持多链展示变量）。"""
            cfg = get_config()
            evm_raw = (cfg.get("usdt_deposit_address") or "").strip()
            sol = (cfg.get("pay_deposit_solana") or "").strip()
            ton = (cfg.get("pay_deposit_ton") or "").strip()
            tron = (cfg.get("pay_deposit_tron") or "").strip()
            if not evm_raw and not sol and not ton and not tron:
                await update.message.reply_text(
                    t(self.locale, "cmd_pay_not_configured"),
                    parse_mode="HTML",
                )
                return
            prov_raw = (cfg.get("crypto_pay_provider") or "").strip() or "OKX"
            blocks: list[str] = [
                t(self.locale, "cmd_pay_head", provider=escape(prov_raw))
            ]
            net_raw = (cfg.get("usdt_network") or "").strip()
            if net_raw:
                blocks.append(
                    t(
                        self.locale,
                        "cmd_pay_note_network_hint",
                        hint=escape(net_raw),
                    )
                )
            evm_disp = normalize_eth_address(evm_raw) or evm_raw
            if evm_raw:
                blocks.append(
                    t(
                        self.locale,
                        "cmd_pay_line_evm",
                        addr=escape(evm_disp),
                    )
                )
            if cfg.get("pay_polygon_same_as_evm") and evm_raw:
                blocks.append(
                    t(
                        self.locale,
                        "cmd_pay_line_polygon",
                        addr=escape(evm_disp),
                    )
                )
            if sol:
                blocks.append(
                    t(self.locale, "cmd_pay_line_solana", addr=escape(sol))
                )
            if ton:
                blocks.append(
                    t(self.locale, "cmd_pay_line_ton", addr=escape(ton))
                )
            if tron:
                blocks.append(
                    t(self.locale, "cmd_pay_line_tron", addr=escape(tron))
                )
            blocks.append(t(self.locale, "cmd_pay_footer"))
            text = "\n\n".join(blocks)
            await update.message.reply_text(text, parse_mode="HTML")

        async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not self.is_subscribed(update.effective_chat.id):
                await update.message.reply_text(
                    t(self.locale, "cmd_status_need_start")
                )
                return
            cfg = get_config()
            health = self.storage.get_source_health()
            text = format_status_text(
                health,
                scrape_min=int(cfg.get("scrape_interval_minutes", 2)),
                chain_min=int(cfg.get("chain_interval_minutes", 6)),
                alert_mode=str(cfg.get("telegram_alert_mode", "instant")),
                gecko_networks=list(cfg.get("gecko_terminal_networks") or []),
                locale=self.locale,
            )
            await update.message.reply_text(text)

        async def settings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            row = self.storage.subscriber_get(cid)
            if not row:
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            eff_loc = effective_locale(row["settings"], self.locale)
            lines = [
                t(self.locale, "cmd_settings_title"),
                t(self.locale, "cmd_settings_plan", plan=row["plan"]),
                t(self.locale, "cmd_settings_locale", locale=eff_loc),
                t(
                    self.locale,
                    "cmd_settings_filters",
                    filters=_filters_lines(row["settings"]),
                ),
            ]
            pw = self.storage.pay_wallet_get(cid) or row["settings"].get(
                "pay_eth_wallet"
            )
            if pw:
                lines.append(
                    t(self.locale, "cmd_settings_pay_wallet", wallet=pw)
                )
            body = "\n".join(lines)
            await update.message.reply_text(body)

        async def filter_exchanges_cmd(
            update: Update, context: ContextTypes.DEFAULT_TYPE
        ):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(
                    t(self.locale, "cmd_filter_ex_usage")
                    + "\n"
                    + ", ".join(sorted(KNOWN_EXCHANGES))
                )
                return
            raw = " ".join(context.args).strip()
            if raw.lower() == "all":
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"exchanges": None}
                )
            else:
                names = parse_comma_list(raw)
                bad = [n for n in names if n not in KNOWN_EXCHANGES]
                if bad:
                    await update.message.reply_text(
                        t(self.locale, "cmd_filter_bad_ex")
                        + "\n"
                        + ", ".join(sorted(KNOWN_EXCHANGES))
                    )
                    return
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"exchanges": names}
                )
            if ok:
                await update.message.reply_text(t(self.locale, "cmd_filter_ok"))

        async def filter_events_cmd(
            update: Update, context: ContextTypes.DEFAULT_TYPE
        ):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(
                    t(self.locale, "cmd_filter_ev_usage")
                )
                return
            raw = " ".join(context.args).strip()
            if raw.lower() == "all":
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"event_types": None}
                )
            else:
                keys = parse_comma_list(raw)
                bad = [k for k in keys if k not in VALID_EVENT_TYPES]
                if bad:
                    await update.message.reply_text(
                        t(self.locale, "cmd_filter_bad_ev")
                    )
                    return
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"event_types": keys}
                )
            if ok:
                await update.message.reply_text(t(self.locale, "cmd_filter_ok"))

        async def filter_chain_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(
                    t(self.locale, "cmd_filter_ch_usage")
                )
                return
            raw_in = " ".join(context.args).strip()
            if raw_in.lower() == "all":
                tiers = ["S", "A", "B", "C"]
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"chain_tiers": tiers}
                )
            else:
                tiers = [x.strip().upper() for x in parse_comma_list(raw_in)]
                valid = {"S", "A", "B", "C"}
                if not tiers or set(tiers) - valid:
                    await update.message.reply_text(
                        t(self.locale, "cmd_filter_bad_ch")
                    )
                    return
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"chain_tiers": tiers}
                )
            if ok:
                await update.message.reply_text(t(self.locale, "cmd_filter_ok"))

        async def cap_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(t(self.locale, "cmd_cap_usage"))
                return
            raw = context.args[0].strip().lower()
            if raw in ("off", "none", "unlimited", "0"):
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"daily_instant_cap": None}
                )
            else:
                try:
                    n = int(raw)
                except ValueError:
                    await update.message.reply_text(
                        t(self.locale, "cmd_cap_bad")
                    )
                    return
                if n < 1 or n > 5000:
                    await update.message.reply_text(
                        t(self.locale, "cmd_cap_bad")
                    )
                    return
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"daily_instant_cap": n}
                )
            if ok:
                await update.message.reply_text(t(self.locale, "cmd_cap_ok"))

        async def brief_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(t(self.locale, "cmd_brief_usage"))
                return
            mode = context.args[0].strip().lower()
            if mode in ("template", "plain", "off"):
                patch = {"prefer_template": True}
            elif mode in ("llm", "auto", "follow"):
                patch = {"prefer_template": None}
            else:
                await update.message.reply_text(t(self.locale, "cmd_brief_bad"))
                return
            ok, _ = self.storage.subscriber_merge_settings(cid, patch)
            if ok:
                await update.message.reply_text(t(self.locale, "cmd_brief_ok"))

        async def digest_size_cmd(
            update: Update, context: ContextTypes.DEFAULT_TYPE
        ):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(
                    t(self.locale, "cmd_digest_size_usage")
                )
                return
            sz = context.args[0].strip().lower()
            if sz not in ("short", "standard", "long"):
                await update.message.reply_text(
                    t(self.locale, "cmd_digest_size_bad")
                )
                return
            if sz == "standard":
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"digest_length": None}
                )
            else:
                ok, _ = self.storage.subscriber_merge_settings(
                    cid, {"digest_length": sz}
                )
            if ok:
                await update.message.reply_text(
                    t(self.locale, "cmd_digest_size_ok", size=sz)
                )

        async def bind_wallet_cmd(
            update: Update, context: ContextTypes.DEFAULT_TYPE
        ):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_bind_wallet_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(
                    t(self.locale, "cmd_bind_wallet_usage")
                )
                return
            raw_arg = context.args[0].strip()
            if raw_arg.lower() in (
                "clear",
                "off",
                "none",
                "delete",
                "reset",
            ):
                self.storage.pay_wallet_clear(cid)
                await update.message.reply_text(
                    t(self.locale, "cmd_bind_wallet_cleared")
                )
                return
            merged = " ".join(context.args).strip()
            norm = normalize_eth_address(merged)
            if not norm:
                await update.message.reply_text(
                    t(self.locale, "cmd_bind_wallet_bad")
                )
                return
            ok, reason = self.storage.pay_wallet_set(cid, norm)
            if not ok:
                if reason == "wallet_in_use":
                    await update.message.reply_text(
                        t(self.locale, "cmd_bind_wallet_in_use")
                    )
                elif reason == "not_subscribed":
                    await update.message.reply_text(
                        t(self.locale, "cmd_bind_wallet_need_start")
                    )
                else:
                    await update.message.reply_text(
                        t(self.locale, "cmd_bind_wallet_db")
                    )
                return
            await update.message.reply_text(
                t(self.locale, "cmd_bind_wallet_ok", wallet=norm)
            )

        async def plan_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_plan_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(t(self.locale, "cmd_plan_usage"))
                return
            p = context.args[0].strip().lower()
            if p not in ("free", "pro"):
                await update.message.reply_text(
                    t(self.locale, "cmd_plan_unknown")
                )
                return
            if p == "pro":
                admins = get_config().get("admin_chat_ids") or frozenset()
                if admins and cid not in admins:
                    await update.message.reply_text(
                        t(self.locale, "cmd_plan_admin_only")
                    )
                    return
            if self.storage.subscriber_set_plan(cid, p):
                await update.message.reply_text(
                    t(self.locale, "cmd_plan_ok", plan=p)
                )

        async def feedback_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if update.effective_chat.type != ChatType.PRIVATE:
                await update.message.reply_text(
                    t(self.locale, "cmd_feedback_private_only")
                )
                return
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_feedback_need_start")
                )
                return
            args = context.args or []
            if not args:
                await update.message.reply_text(
                    t(self.locale, "cmd_feedback_usage")
                )
                return
            first = args[0].strip().lower()
            if first in _FEEDBACK_TAGS:
                if len(args) < 2:
                    await update.message.reply_text(
                        t(self.locale, "cmd_feedback_tag_need_text")
                    )
                    return
                category = first
                body = " ".join(args[1:]).strip()
            else:
                category = "general"
                body = " ".join(args).strip()
            if not body:
                await update.message.reply_text(
                    t(self.locale, "cmd_feedback_usage")
                )
                return
            if len(body) > 3500:
                await update.message.reply_text(
                    t(self.locale, "cmd_feedback_too_long")
                )
                return
            try:
                fid = self.storage.feedback_insert(cid, category, body)
            except Exception:
                logger.exception("feedback_insert failed chat_id=%s", cid)
                await update.message.reply_text(
                    t(self.locale, "cmd_feedback_fail")
                )
                return
            await update.message.reply_text(
                t(self.locale, "cmd_feedback_ok", fid=fid)
            )
            cfg = get_config()
            admins = cfg.get("admin_chat_ids") or frozenset()
            if admins:
                snippet = body.replace("\n", " ")[:400]
                note = f"[feedback #{fid}] chat={cid} [{category}]\n{snippet}"
                for aid in admins:
                    if aid == cid:
                        continue
                    try:
                        await context.bot.send_message(chat_id=aid, text=note)
                    except TelegramError:
                        logger.warning(
                            "feedback admin notify failed admin_id=%s", aid
                        )

        async def research_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if update.effective_chat.type != ChatType.PRIVATE:
                await update.message.reply_text(
                    t(self.locale, "cmd_research_private_only")
                )
                return
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_research_need_start")
                )
                return
            cfg = get_config()
            if not research_agent_available(cfg):
                await update.message.reply_text(
                    t(self.locale, "cmd_research_disabled")
                )
                return
            question = " ".join(context.args or []).strip()
            if not question:
                await update.message.reply_text(
                    t(self.locale, "cmd_research_usage")
                )
                return
            row = self.storage.subscriber_get(cid)
            plan = (row or {}).get("plan") or "free"
            qdaily = (
                cfg.get("research_quota_pro")
                if str(plan).lower() == "pro"
                else cfg.get("research_quota_free")
            )
            qdaily = int(qdaily if qdaily is not None else 0)
            ok_consume, used = self.storage.subscriber_try_consume_research(
                cid, quota=qdaily
            )
            if not ok_consume:
                await update.message.reply_text(
                    t(
                        self.locale,
                        "cmd_research_quota",
                        used=used,
                        limit=qdaily,
                    )
                )
                return
            eff_loc = (
                effective_locale(row["settings"], self.locale)
                if row
                else self.locale
            )
            await context.bot.send_chat_action(
                chat_id=cid, action=ChatAction.TYPING
            )
            prior = get_llm_transcript(context.application, cid, cfg)
            answer, new_t = await run_research_agent(
                self.storage,
                question,
                locale=eff_loc,
                cfg=cfg,
                transcript=prior,
            )
            if not answer:
                await update.message.reply_text(
                    t(self.locale, "cmd_research_fail")
                )
                return
            set_llm_transcript(context.application, cid, new_t, cfg)
            max_chunk = 3900
            for i in range(0, len(answer), max_chunk):
                await update.message.reply_text(answer[i : i + max_chunk])

        async def newchat_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if update.effective_chat.type != ChatType.PRIVATE:
                return
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_research_need_start")
                )
                return
            clear_llm_transcript(context.application, cid)
            await update.message.reply_text(
                t(self.locale, "cmd_newchat_ok")
            )

        async def unknown_plain_text(
            update: Update, context: ContextTypes.DEFAULT_TYPE
        ):
            cid = update.effective_chat.id
            if not update.message or not update.message.text:
                return
            raw = (update.message.text or "").strip()
            if not raw:
                return
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_research_need_start")
                )
                return
            cfg = get_config()
            if research_agent_available(cfg) and cfg.get(
                "llm_private_chat_enabled", True
            ):
                row = self.storage.subscriber_get(cid)
                plan = (row or {}).get("plan") or "free"
                qdaily = (
                    cfg.get("research_quota_pro")
                    if str(plan).lower() == "pro"
                    else cfg.get("research_quota_free")
                )
                qdaily = int(qdaily if qdaily is not None else 0)
                ok_consume, used = self.storage.subscriber_try_consume_research(
                    cid, quota=qdaily
                )
                if not ok_consume:
                    await update.message.reply_text(
                        t(
                            self.locale,
                            "cmd_research_quota",
                            used=used,
                            limit=qdaily,
                        )
                    )
                    return
                eff_loc = (
                    effective_locale(row["settings"], self.locale)
                    if row
                    else self.locale
                )
                logger.info(
                    "Telegram: LLM private chat message chat_id=%s",
                    cid,
                )
                prior = get_llm_transcript(context.application, cid, cfg)
                await context.bot.send_chat_action(
                    chat_id=cid, action=ChatAction.TYPING
                )
                answer, new_t = await run_research_agent(
                    self.storage,
                    raw,
                    locale=eff_loc,
                    cfg=cfg,
                    transcript=prior,
                )
                if not answer:
                    await update.message.reply_text(
                        t(self.locale, "cmd_research_fail")
                    )
                    return
                set_llm_transcript(context.application, cid, new_t, cfg)
                max_chunk = 3900
                for i in range(0, len(answer), max_chunk):
                    await update.message.reply_text(answer[i : i + max_chunk])
                return

            logger.info(
                "Telegram: private plain text (no slash command) chat_id=%s",
                cid,
            )
            await update.message.reply_text(
                t(self.locale, "cmd_fallback_plain_text")
            )

        async def locale_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            cid = update.effective_chat.id
            if not self.is_subscribed(cid):
                await update.message.reply_text(
                    t(self.locale, "cmd_settings_need_start")
                )
                return
            if not context.args:
                await update.message.reply_text(
                    t(self.locale, "cmd_locale_usage")
                )
                return
            raw = context.args[0].strip().lower()
            if raw in ("reset", "default", "bot"):
                ok, _ = self.storage.subscriber_merge_settings(cid, {"locale": None})
                if ok:
                    await update.message.reply_text(
                        t(self.locale, "cmd_locale_reset")
                    )
                return
            if raw not in ("zh", "en"):
                await update.message.reply_text(
                    t(self.locale, "cmd_locale_unknown")
                )
                return
            ok, _ = self.storage.subscriber_merge_settings(cid, {"locale": raw})
            if ok:
                await update.message.reply_text(
                    t(self.locale, "cmd_locale_ok", locale=raw)
                )

        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("stop", stop))
        app.add_handler(CommandHandler("recent", recent))
        app.add_handler(CommandHandler("test", test_push))
        app.add_handler(CommandHandler("help", help_cmd))
        app.add_handler(CommandHandler("upgrade", upgrade_cmd))
        app.add_handler(CommandHandler("pay", pay_cmd))
        app.add_handler(CommandHandler("bind_wallet", bind_wallet_cmd))
        app.add_handler(CommandHandler("status", status_cmd))
        app.add_handler(CommandHandler("settings", settings_cmd))
        app.add_handler(CommandHandler("filter_exchanges", filter_exchanges_cmd))
        app.add_handler(CommandHandler("filter_events", filter_events_cmd))
        app.add_handler(CommandHandler("filter_chain", filter_chain_cmd))
        app.add_handler(CommandHandler("cap", cap_cmd))
        app.add_handler(CommandHandler("brief", brief_cmd))
        app.add_handler(CommandHandler("digest_size", digest_size_cmd))
        app.add_handler(CommandHandler("plan", plan_cmd))
        app.add_handler(CommandHandler("feedback", feedback_cmd))
        app.add_handler(CommandHandler("research", research_cmd))
        app.add_handler(
            CommandHandler(["newchat", "clearchat"], newchat_cmd)
        )
        app.add_handler(CommandHandler("locale", locale_cmd))
        app.add_handler(
            MessageHandler(
                filters.ChatType.PRIVATE
                & filters.TEXT
                & ~filters.COMMAND,
                unknown_plain_text,
            )
        )
        app.add_error_handler(NotificationBot._on_error)
        app.run_polling(drop_pending_updates=True)
