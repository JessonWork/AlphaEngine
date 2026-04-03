"""
交易所 / 链上采集 → 解析 → 入库 → 推送 / Webhook 管道。

**入口（内部契约 · 盒 1）**
    - `run_pipeline(storage, bot)`：按 `FETCHERS` 轮询各所；单所失败仅记健康并继续。
    - `run_chain_pipeline(...)`：GeckoTerminal（必选）+ 可选 Apify X；Gecko 失败则整段返回。
    - 每条 **新入库** 交所公告经 ``core.flows.exchange_listing``：**Fabric 事实包 → 分析 → 风控 outlook → 执行 outlook**
      （与 ``value_flow.run_exchange_listing_phases`` 等价副作用；执行仍为 API INTENT，管道不自动报单，见 PRD M-EXE）。
    - 链上池扫描在 ``ALPHAENGINE_PIPELINE_OS_AUDIT`` 开启时写入 ``os_audit_events``（与交所管道一致）。

**幂等**
    - 公告：`Storage.save_announcement` 以 URL 等键去重；重复返回不增量计数。
    - 日报等作业：`ingest_runs` + `ingest_mark_success`（见 `delivery/digest`）。

**可观测**
    - 每所 / Gecko / Apify：`Storage.record_fetch_health` → `bot_metadata.source_health`，
      由 Bot `/status` 展示（含 `last_run_at`、`last_items`、`last_new`）。
    - 每轮管道结束：`set_pipeline_*_round_snapshot` → `bot_metadata`；`GET /health` 可选返回
      `pipeline_exchange_round` / `pipeline_chain_round`（同轮次多源对照）。

**错误语义**
    - 抓取异常：记录 `record_fetch_health(..., ok=False, error=...)`，不抛到调度器。
    - 连续失败退避：`SIGNALX_FETCH_BACKOFF` 非 0 时写入 `backoff_until`，本轮调度跳过该源（交所 / Gecko / ApifyX 各自独立）。
    - Telegram 推送失败：单用户 `logger.exception`，不中断同条其他订阅者。
"""

import logging
import math
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from ulid import ULID
from .scrapers.api_bybit import BybitAPIFetcher
from .scrapers.binance import BinanceScraper
from .scrapers.bitget import BitgetScraper
from .scrapers.gateio import GateIOScraper
from .scrapers.huobi import HuobiScraper
from .scrapers.okx import OKXScraper
from ...foundation.config import get_config
from ..normalization.parser import parse_announcement_from_item
from ..storage import Storage
from ..delivery.bot import NotificationBot
from .fetchers.geckoterminal import GeckoTerminalFetcher
from .fetchers.apify_x import ApifyXFetcher
from ...analysis.signals import (
    ScoredSignal,
    apply_chain_total_okx_blend,
    chain_okx_blend_weight,
    score_signal,
)
from ...analysis.signals.chain_okx import chain_okx_feature_bundle
from ...foundation.subscriber_prefs import (
    KNOWN_EXCHANGES,
    announcement_allowed,
    chain_tier_instant_allowed,
    daily_instant_cap,
    effective_locale,
    user_wants_template_only,
)
from ...foundation.i18n import format_chain_signal_alert, format_exchange_alert
from ..delivery.quiet_hours import is_quiet_hours_utc, parse_quiet_hours
from ...foundation.value_flow import (
    chain_delivery_risk,
    run_chain_listing_analysis_phases,
)
from ...flows.exchange_listing import run_exchange_listing_os_flow
from ...platform.audit import PhaseAuditBuffer
from harness.runtime.agent.llm_briefing import (
    build_chain_briefing,
    build_exchange_briefing,
    llm_briefing_enabled,
)
from ..delivery.webhook_delivery import (
    deliver_webhook_from_config,
    engine_fusion_payload,
    exchange_announcement_payload,
    scored_signal_payload,
)
logger = logging.getLogger(__name__)


def _intelligence_summary_for_assessment_id(
    storage: Storage, assessment_id: Any
) -> dict[str, Any] | None:
    if assessment_id is None:
        return None
    try:
        aid = int(assessment_id)
    except (TypeError, ValueError):
        return None
    try:
        from ..assessment.public_summary import (
            intelligence_summary_dict_from_assessment_row,
        )

        ar = storage.get_intelligence_assessment_by_id(aid)
        if ar is not None:
            return intelligence_summary_dict_from_assessment_row(ar)
    except KeyError:
        pass
    return None

def _exchange_fetchers(cfg: dict) -> list[tuple[str, Any]]:
    """按配置构造各所抓取器（Gate.io 可注入 v4 Key/Secret）。"""
    return [
        ("Bybit", BybitAPIFetcher()),  # Official API
        ("Binance", BinanceScraper()),
        ("OKX", OKXScraper()),
        ("Bitget", BitgetScraper()),
        (
            "Gate.io",
            GateIOScraper(
                api_key=cfg.get("gateio_api_key") or None,
                api_secret=cfg.get("gateio_api_secret") or None,
            ),
        ),
        ("Huobi", HuobiScraper()),
    ]


# 导入时快照（仅兼容旧文档/外部 `from pipeline import FETCHERS`）；**不得**在导入阶段调用
# `get_config()`（会强制要求 DATABASE_URL，阻断无 DB 的 pytest 收集）。Gate 等密钥以 `run_pipeline`
# 内 `_exchange_fetchers(get_config())` 为准。
FETCHERS = _exchange_fetchers({})


def _group_exchange_subs(subs, ann, cfg: dict):
    llm_on = llm_briefing_enabled(cfg)
    by_key: dict[tuple[str, bool], list] = defaultdict(list)
    for sub in subs:
        st = sub.get("settings") or {}
        if not announcement_allowed(ann, st, known_exchanges=KNOWN_EXCHANGES):
            continue
        loc = effective_locale(st, cfg.get("bot_locale", "zh"))
        use_llm = llm_on and not user_wants_template_only(st)
        by_key[(loc, use_llm)].append(sub)
    return by_key


def _group_chain_subs(chain_subs, tier, cfg: dict):
    llm_on = llm_briefing_enabled(cfg)
    by_key: dict[tuple[str, bool], list] = defaultdict(list)
    for sub in chain_subs:
        st = sub.get("settings") or {}
        if not chain_tier_instant_allowed(
            sub.get("plan") or "free", tier, st
        ):
            continue
        loc = effective_locale(st, cfg.get("bot_locale", "zh"))
        use_llm = llm_on and not user_wants_template_only(st)
        by_key[(loc, use_llm)].append(sub)
    return by_key


async def run_pipeline(storage: Storage, bot: NotificationBot):
    """Fetch announcements from all exchanges, parse, save, and push to subscribers."""
    cfg = get_config()
    instant = cfg.get("telegram_alert_mode", "instant") in ("instant", "both")
    subs = bot.get_subscribers()
    logger.info("Exchange pipeline: %d Telegram subscriber(s)", len(subs))
    if not subs:
        logger.warning(
            "尚无订阅者：请在 Bot 对话里发送 /start，否则新公告不会发到任何人。"
        )

    round_sources: dict[str, Any] = {}
    for exchange, fetcher in _exchange_fetchers(cfg):
        skip, why = storage.fetch_should_skip_backoff(exchange)
        if skip:
            logger.info(
                "Exchange fetch skipped (backoff) %s: %s", exchange, why
            )
            round_sources[exchange] = {
                "skipped": True,
                "reason": (why or "")[:300],
            }
            continue
        try:
            items = await fetcher.fetch()
        except Exception as e:
            logger.warning("Exchange fetch failed (%s): %s", exchange, e)
            storage.record_fetch_health(exchange, ok=False, error=str(e))
            round_sources[exchange] = {
                "ok": False,
                "error": str(e)[:400],
            }
            continue
        new_ann = 0
        for item in items:
            ann = parse_announcement_from_item(exchange, item)
            if not ann:
                continue
            aid = storage.save_announcement(ann)
            if aid is None:
                continue
            new_ann += 1
            audit_buf: PhaseAuditBuffer | None = None
            if cfg.get("pipeline_os_audit"):
                audit_buf = PhaseAuditBuffer(run_id=str(ULID()))
            flow, _os_fact, _os_sig = run_exchange_listing_os_flow(
                storage, ann, aid, cfg, instant=instant, audit=audit_buf
            )
            if audit_buf is not None and audit_buf.steps:
                try:
                    audit_buf.persist(storage)
                except Exception:
                    logger.exception("OS audit persist failed ann_id=%s", aid)
            ex_tier = flow.priority_tier
            sig_id = flow.exchange_signal_id
            eng_block = flow.engine_block
            intel_ex = _intelligence_summary_for_assessment_id(
                storage, flow.intelligence_assessment_id
            )
            await deliver_webhook_from_config(
                cfg,
                exchange_announcement_payload(
                    ann,
                    priority_tier=ex_tier,
                    signal_id=sig_id,
                    engine_signal=eng_block,
                    intelligence_summary=intel_ex,
                ),
            )
            if flow.fusion_block:
                intel_fu = _intelligence_summary_for_assessment_id(
                    storage,
                    flow.fusion_block.get("intelligence_assessment_id"),
                )
                await deliver_webhook_from_config(
                    cfg,
                    engine_fusion_payload(
                        flow.fusion_block,
                        intelligence_summary=intel_fu,
                    ),
                )
            if (
                flow.delivery_risk.instant_mode_enabled
                and flow.delivery_risk.tier_eligible_for_instant
            ):
                qh = parse_quiet_hours(cfg.get("quiet_hours"))
                if qh and is_quiet_hours_utc(
                    datetime.now(timezone.utc),
                    str(cfg.get("quiet_hours_timezone") or "UTC"),
                    qh,
                ):
                    logger.info(
                        "Exchange skip instant Telegram (quiet hours): %s %s",
                        ann.exchange,
                        (ann.raw_title or "")[:80],
                    )
                else:
                    for (loc, use_llm), same_loc_subs in _group_exchange_subs(
                        subs, ann, cfg
                    ).items():
                        if use_llm:
                            msg_text = await build_exchange_briefing(
                                ann, priority_tier=ex_tier, locale=loc, cfg=cfg
                            )
                            if not msg_text:
                                msg_text = format_exchange_alert(
                                    ann, loc, priority_tier=ex_tier
                                )
                        else:
                            msg_text = format_exchange_alert(
                                ann, loc, priority_tier=ex_tier
                            )
                        for sub in same_loc_subs:
                            cap = daily_instant_cap(sub.get("settings") or {})
                            ok, _u = storage.subscriber_try_consume_instant(
                                sub["chat_id"], cap=cap
                            )
                            if not ok:
                                logger.info(
                                    "Exchange skip instant (daily cap=%s): chat_id=%s",
                                    cap,
                                    sub["chat_id"],
                                )
                                continue
                            try:
                                await bot.send_plain_text(
                                    sub["chat_id"], msg_text
                                )
                            except Exception:
                                logger.exception(
                                    "Telegram push failed (exchange=%s chat_id=%s)",
                                    exchange,
                                    sub["chat_id"],
                                )
            elif instant and not flow.delivery_risk.tier_eligible_for_instant:
                allowed_instant = cfg.get("instant_exchange_tiers") or frozenset(
                    {"S", "A"}
                )
                logger.info(
                    "Exchange skip instant push (tier=%s, allowed=%s): %s %s",
                    ex_tier,
                    sorted(allowed_instant),
                    ann.exchange,
                    (ann.raw_title or "")[:80],
                )
        storage.record_fetch_health(
            exchange,
            ok=True,
            items_fetched=len(items),
            new_saved=new_ann,
        )
        round_sources[exchange] = {
            "ok": True,
            "items_fetched": len(items),
            "new_saved": new_ann,
        }
        logger.info(
            "Exchange pipeline (%s): %d raw item(s), %d new announcement(s)",
            exchange,
            len(items),
            new_ann,
        )

    storage.set_pipeline_exchange_round_snapshot(sources=round_sources)


async def run_chain_pipeline(
    storage: Storage,
    bot: NotificationBot,
    gecko_fetcher: GeckoTerminalFetcher | None = None,
    apify_token: str = "",
    kol_usernames: list | None = None,
):
    """
    Stage 1: GeckoTerminal new pools. Stage 2: optional Apify X for KOL mentions.
    Score, cross-validate with CEX, push S/A tier to subscribers.
    """
    storage.init_signals_db()
    cfg = get_config()
    instant_chain = cfg.get("telegram_alert_mode", "instant") in ("instant", "both")
    chain_subs = bot.get_subscribers()
    logger.info(
        "Chain pipeline: %d subscriber(s) for S/A signal push",
        len(chain_subs),
    )
    fetcher = gecko_fetcher or GeckoTerminalFetcher()

    chain_round: dict[str, Any] = {}
    g_skip, g_why = storage.fetch_should_skip_backoff("GeckoTerminal")
    if g_skip:
        logger.info("Chain pipeline skipped (Gecko backoff): %s", g_why)
        chain_round["GeckoTerminal"] = {
            "skipped": True,
            "reason": (g_why or "")[:300],
        }
        storage.set_pipeline_chain_round_snapshot(sources=chain_round)
        return

    x_by_symbol: dict[str, "XSignal"] = {}
    if apify_token and kol_usernames:
        ax_skip, ax_why = storage.fetch_should_skip_backoff("ApifyX")
        if ax_skip:
            logger.info("ApifyX fetch skipped (backoff): %s", ax_why)
            chain_round["ApifyX"] = {
                "skipped": True,
                "reason": (ax_why or "")[:300],
            }
        else:
            try:
                x_fetcher = ApifyXFetcher(token=apify_token, usernames=kol_usernames)
                for xs in x_fetcher.fetch_x_signals():
                    if xs.token_symbol:
                        x_by_symbol[xs.token_symbol.upper()] = xs
                storage.record_fetch_health(
                    "ApifyX", ok=True, items_fetched=len(x_by_symbol)
                )
                chain_round["ApifyX"] = {
                    "ok": True,
                    "kol_symbols": len(x_by_symbol),
                }
            except Exception as e:
                logger.exception(
                    "Apify X fetch raised; continuing without KOL mentions"
                )
                storage.record_fetch_health("ApifyX", ok=False, error=str(e))
                chain_round["ApifyX"] = {
                    "ok": False,
                    "error": str(e)[:400],
                }

    logger.info(
        "Chain pipeline: %d KOL $SYMBOL keys for cross-match",
        len(x_by_symbol),
    )

    try:
        chain_signals = await fetcher.fetch_new_pools()
        storage.record_fetch_health(
            "GeckoTerminal",
            ok=True,
            items_fetched=len(chain_signals),
        )
        chain_round["GeckoTerminal"] = {
            "ok": True,
            "pools_fetched": len(chain_signals),
        }
    except Exception as e:
        logger.exception("GeckoTerminal fetch_new_pools failed")
        storage.record_fetch_health("GeckoTerminal", ok=False, error=str(e))
        chain_round["GeckoTerminal"] = {
            "ok": False,
            "error": str(e)[:400],
        }
        storage.set_pipeline_chain_round_snapshot(sources=chain_round)
        return

    logger.info("Chain pipeline: GeckoTerminal returned %d pool(s)", len(chain_signals))

    for cs in chain_signals:
        symbol = cs.symbol or ""
        on_main, on_secondary = storage.is_token_on_exchanges(symbol)
        x_signal = x_by_symbol.get(symbol.upper()) if symbol else None

        chain_s, x_s, ex_s, total, tier = score_signal(
            chain_signal=cs,
            x_signal=x_signal,
            on_main_exchanges=on_main,
            on_secondary_exchanges=on_secondary,
        )
        _ch_applied, _ch_okx = chain_okx_feature_bundle(cs.symbol)
        _okx_r = _ch_okx.get("feat_return_1bar")
        _okx_rf: float | None = None
        if isinstance(_okx_r, (int, float)) and math.isfinite(float(_okx_r)):
            _okx_rf = float(_okx_r)
        total, tier = apply_chain_total_okx_blend(
            total, tier, okx_daily_return=_okx_rf
        )
        _audit = dict(_ch_okx)
        _bw = chain_okx_blend_weight()
        if _bw > 0.0 and _okx_rf is not None:
            _audit["chain_okx_score_blend_weight"] = round(_bw, 4)
            _audit["chain_f_okx_daily_return"] = round(float(_okx_rf), 6)

        scored_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if cs.chain.upper() == "ETH":
            network = "eth"
        elif cs.chain.upper() == "BSC":
            network = "bsc"
        else:
            network = cs.chain.lower()
        dex_url = f"https://www.geckoterminal.com/{network}/tokens/{cs.token_address}"

        signal = ScoredSignal(
            token_address=cs.token_address,
            chain=cs.chain,
            symbol=cs.symbol,
            chain_signal=cs,
            x_signal=x_signal,
            on_main_exchanges=on_main,
            on_secondary_exchanges=on_secondary,
            chain_score=chain_s,
            x_score=x_s,
            exchange_score=ex_s,
            total_score=total,
            tier=tier,
            scored_at=scored_at,
            dex_url=dex_url,
            market_feature_extra=_audit,
            feature_applied=_ch_applied,
        )

        audit_buf: PhaseAuditBuffer | None = None
        if cfg.get("pipeline_os_audit"):
            audit_buf = PhaseAuditBuffer(run_id=str(ULID()))
            audit_buf.record(
                "chain_signal",
                "pre_analysis",
                symbol=signal.symbol or "",
                tier=str(signal.tier.value),
                chain=signal.chain or "",
            )

        analysis = run_chain_listing_analysis_phases(storage, signal, cfg)
        if audit_buf is not None:
            audit_buf.record(
                "chain_analysis",
                "persisted",
                scored_row_id=analysis.scored_row_id,
                fusion=bool(analysis.fusion_block),
            )
            try:
                audit_buf.persist(storage)
            except Exception:
                logger.exception("OS chain audit persist failed")
        scored_row_id = analysis.scored_row_id
        fu = analysis.fusion_block
        if fu:
            intel_fu = _intelligence_summary_for_assessment_id(
                storage, fu.get("intelligence_assessment_id")
            )
            await deliver_webhook_from_config(
                cfg,
                engine_fusion_payload(fu, intelligence_summary=intel_fu),
            )

        cr = chain_delivery_risk(
            cfg,
            tier,
            instant_chain=instant_chain,
            chain_subs=chain_subs,
        )
        if not cr.instant_mode_enabled:
            continue
        if not cr.tier_eligible_for_instant:
            continue
        if not cr.any_subscriber_wants_instant:
            continue
        if not storage.was_signal_pushed_recently(
            cs.token_address, cs.chain, tier.value, hours=24
        ):
            sent = 0
            qh = parse_quiet_hours(cfg.get("quiet_hours"))
            quiet_now = bool(
                qh
                and is_quiet_hours_utc(
                    datetime.now(timezone.utc),
                    str(cfg.get("quiet_hours_timezone") or "UTC"),
                    qh,
                )
            )
            if quiet_now:
                logger.info(
                    "Chain skip instant Telegram (quiet hours): %s %s",
                    cs.symbol,
                    tier.value,
                )
            else:
                for (loc, use_llm), same_loc_subs in _group_chain_subs(
                    chain_subs, tier, cfg
                ).items():
                    if use_llm:
                        msg_text = await build_chain_briefing(
                            signal, locale=loc, cfg=cfg
                        )
                        if not msg_text:
                            msg_text = format_chain_signal_alert(signal, loc)
                    else:
                        msg_text = format_chain_signal_alert(signal, loc)
                    for sub in same_loc_subs:
                        cap = daily_instant_cap(sub.get("settings") or {})
                        ok, _u = storage.subscriber_try_consume_instant(
                            sub["chat_id"], cap=cap
                        )
                        if not ok:
                            logger.info(
                                "Chain skip instant (daily cap=%s): chat_id=%s",
                                cap,
                                sub["chat_id"],
                            )
                            continue
                        try:
                            await bot.send_plain_text(sub["chat_id"], msg_text)
                            sent += 1
                        except Exception:
                            logger.exception(
                                "Telegram chain push failed (chat_id=%s)",
                                sub["chat_id"],
                            )
            if sent > 0 or quiet_now:
                storage.mark_signal_pushed(
                    cs.token_address, cs.chain, tier.value
                )
                chain_sig_id = None
                if scored_row_id is not None:
                    chain_sig_id = storage.record_chain_signal_emission(
                        scored_row_id,
                        signal,
                        emit_reason="quiet_hours"
                        if quiet_now and sent == 0
                        else "telegram",
                    )
                snap = (
                    storage.api_get_scored_signal_by_id(int(scored_row_id))
                    if scored_row_id is not None
                    else None
                )
                intel_summary = _intelligence_summary_for_assessment_id(
                    storage,
                    (snap or {}).get("intelligence_assessment_id"),
                )
                snap_ulid = (
                    str(snap["public_signal_id"]).strip()
                    if snap and snap.get("public_signal_id")
                    else None
                )
                chain_row = (
                    storage.api_get_chain_signal_by_id(int(chain_sig_id))
                    if chain_sig_id is not None
                    else None
                )
                chain_emit_ulid = (
                    str(chain_row["public_signal_id"]).strip()
                    if chain_row and chain_row.get("public_signal_id")
                    else None
                )
                await deliver_webhook_from_config(
                    cfg,
                    scored_signal_payload(
                        signal,
                        signal_id=chain_sig_id,
                        scored_signal_id=scored_row_id,
                        public_signal_id=snap_ulid,
                        chain_public_signal_id=chain_emit_ulid,
                        intelligence_summary=intel_summary,
                    ),
                )

    chain_round["summary"] = {"pools_in_run": len(chain_signals)}
    storage.set_pipeline_chain_round_snapshot(sources=chain_round)
