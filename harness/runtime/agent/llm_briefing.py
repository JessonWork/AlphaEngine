"""
Optional LLM briefing for Telegram pushes (exchange / chain / digest).

Requires OPENAI_API_KEY (or compatible API) when TELEGRAM_PUSH_STYLE=llm.
Fails closed to template text if API errors or URL safety check fails.
"""
from __future__ import annotations

import json
import logging
import re
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from core.intelligence.normalization.models import ExchangeAnnouncement
    from core.analysis.signals.scoring import ScoredSignal

logger = logging.getLogger(__name__)

_FOOTER_ZH = (
    "\n\n—\n⚠️ 以上为基于所提供事实的简报与解读，**不构成投资建议**，请自行核实原文（DYOR）。"
)
_FOOTER_EN = (
    "\n\n—\n⚠️ Briefing for informational purposes only, **not investment advice**. "
    "Verify official sources (DYOR)."
)


def llm_briefing_enabled(cfg: dict) -> bool:
    style = (cfg.get("telegram_push_style") or "template").strip().lower()
    key = (cfg.get("openai_api_key") or "").strip()
    return style == "llm" and bool(key)


_SYSTEM_BASE_ZH = """你是加密货币「情报简报」编辑。你只能根据用户提供的结构化事实撰写内容。
硬性规则：
1. 不得虚构交易所、币种、链接或时间；未在输入中出现的信息一律不写。
2. 「分析与观点」只能是基于公开公告类型的常识性解读（例如上下架对用户意味着什么时间窗口），不得预测价格、不得建议买入卖出、不得称为「必涨/必跌」。
3. 文末「来源」一节必须逐条包含用户提供的所有 official_url（原文链接），不得篡改域名字符串。
4. 若输入信息不足以支撑分析，明确写「信息有限，请以官方原文为准」。
输出语言：中文。"""

_SYSTEM_BASE_EN = """You are a crypto intelligence briefing editor. Use ONLY facts in the user JSON.
Rules:
1. Never invent exchanges, tokens, links, or times.
2. "Analysis & perspective" must be generic interpretation of announcement types only—no price predictions or buy/sell advice.
3. End with a "Sources" section listing every official_url from input, unchanged.
4. If facts are thin, say so clearly.
Output language: English."""

_USER_EXCHANGE_ZH = """请基于下列事实写一条 Telegram 简报（可含小标题），结构建议：
📌 简报
• 要点（2–4 条）
📊 分析与观点（简短，非投资建议）
📎 来源（必须包含 official_url）

事实 JSON：
{payload}
"""

_USER_EXCHANGE_EN = """Write a Telegram briefing from this JSON. Sections: Brief, Bullets, Analysis & perspective (not investment advice), Sources (must include every official_url).

JSON:
{payload}
"""

_USER_CHAIN_ZH = """请基于下列链上信号事实写简报（结构同交易所简报要求）。

事实 JSON：
{payload}
"""

_USER_CHAIN_EN = """Briefing from on-chain signal JSON (same section rules as exchange).

JSON:
{payload}
"""

_USER_DIGEST_ZH = """下列为系统生成的原始日报正文（Markdown）。请改写为更易读的「情报日报」简报，保留**全部链接与 URL**（勿删除、勿改写域名），并增加一段简短的「分析与观点」（非投资建议，可总结窗口内整体节奏）。
若正文过长，可优先保留高信息密度句子。

---
{raw_body}
"""

_USER_DIGEST_EN = """Rewrite this digest Markdown into a cleaner briefing. Keep ALL links/URLs exactly. Add a short "Analysis & perspective" (not investment advice).

---
{raw_body}
"""


async def _chat_completion(
    cfg: dict,
    system: str,
    user: str,
    *,
    max_tokens: int | None = None,
) -> str | None:
    key = (cfg.get("openai_api_key") or "").strip()
    if not key:
        return None
    base = (cfg.get("openai_base_url") or "https://api.openai.com/v1").rstrip("/")
    model = (cfg.get("openai_model") or "gpt-4o-mini").strip()
    timeout = float(cfg.get("llm_timeout_seconds") or 60.0)
    url = f"{base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    mt = max_tokens if max_tokens is not None else 1600
    mt = max(256, min(8192, int(mt)))
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.35,
        "max_tokens": mt,
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            msg = data["choices"][0]["message"]["content"]
            return (msg or "").strip()
    except Exception as e:
        logger.warning("LLM briefing request failed: %s", e)
        return None


def _urls_in_text(text: str) -> set[str]:
    return set(re.findall(r"https?://[^\s\>\]\)\"']+", text or ""))


def _briefing_urls_safe(text: str | None, must_contain: list[str]) -> bool:
    if not text:
        return False
    for u in must_contain:
        if u and u not in text:
            logger.warning("LLM briefing missing required URL; reject output.")
            return False
    return True


async def build_exchange_briefing(
    ann: "ExchangeAnnouncement",
    *,
    priority_tier: str | None,
    locale: str,
    cfg: dict,
) -> str | None:
    if not llm_briefing_enabled(cfg):
        return None
    loc = (locale or "zh").lower()
    is_zh = loc in ("zh", "zh-cn", "cn")
    system = _SYSTEM_BASE_ZH if is_zh else _SYSTEM_BASE_EN
    payload = {
        "priority_tier": priority_tier,
        "exchange": ann.exchange,
        "event_type": ann.event_type.value,
        "official_url": ann.url,
        "published_at": ann.published_at,
        "raw_title": ann.raw_title,
        "token": ann.token,
        "symbol": ann.symbol,
        "contract_type": ann.contract_type,
        "effective_at": ann.effective_at,
    }
    user_t = (
        _USER_EXCHANGE_ZH if is_zh else _USER_EXCHANGE_EN
    ).format(payload=json.dumps(payload, ensure_ascii=False))
    text = await _chat_completion(cfg, system, user_t)
    if not _briefing_urls_safe(text, [ann.url]):
        return None
    return text + (_FOOTER_ZH if is_zh else _FOOTER_EN)


async def build_chain_briefing(
    signal: "ScoredSignal",
    *,
    locale: str,
    cfg: dict,
) -> str | None:
    if not llm_briefing_enabled(cfg):
        return None
    loc = (locale or "zh").lower()
    is_zh = loc in ("zh", "zh-cn", "cn")
    system = _SYSTEM_BASE_ZH if is_zh else _SYSTEM_BASE_EN
    must_urls = [u for u in [signal.dex_url] if u]
    payload = {
        "tier": signal.tier.value,
        "token_address": signal.token_address,
        "chain": signal.chain,
        "symbol": signal.symbol,
        "total_score": signal.total_score,
        "dex_url": signal.dex_url,
        "scored_at": signal.scored_at,
    }
    user_t = (_USER_CHAIN_ZH if is_zh else _USER_CHAIN_EN).format(
        payload=json.dumps(payload, ensure_ascii=False, default=str)
    )
    text = await _chat_completion(cfg, system, user_t)
    if must_urls and not _briefing_urls_safe(text, must_urls):
        return None
    return text + (_FOOTER_ZH if is_zh else _FOOTER_EN)


async def build_digest_briefing(
    raw_body: str,
    *,
    locale: str,
    cfg: dict,
    digest_length: str = "standard",
) -> str | None:
    if not llm_briefing_enabled(cfg):
        return None
    if not (raw_body or "").strip():
        return None
    dl = (digest_length or "standard").strip().lower()
    if dl == "short":
        lim, mt = 6000, 900
    elif dl == "long":
        lim, mt = 28000, 2800
    else:
        lim, mt = 14000, 1600
    loc = (locale or "zh").lower()
    is_zh = loc in ("zh", "zh-cn", "cn")
    system = _SYSTEM_BASE_ZH if is_zh else _SYSTEM_BASE_EN
    input_urls = _urls_in_text(raw_body)
    user_t = (_USER_DIGEST_ZH if is_zh else _USER_DIGEST_EN).format(
        raw_body=raw_body[:lim]
    )
    text = await _chat_completion(cfg, system, user_t, max_tokens=mt)
    if not text:
        return None
    if input_urls:
        present = sum(1 for u in input_urls if u in text)
        need = max(1, int(0.85 * len(input_urls)))
        if present < need:
            logger.warning(
                "Digest LLM URL recall too low (%s/%s); fallback.",
                present,
                len(input_urls),
            )
            return None
    loc_d = (locale or "zh").lower()
    return text + (_FOOTER_ZH if loc_d in ("zh", "zh-cn", "cn") else _FOOTER_EN)
