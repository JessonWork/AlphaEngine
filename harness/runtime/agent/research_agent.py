"""
投研 Agent（Telegram 私聊与 `/research` 等入口共用）：工具调用 + OpenAI Chat Completions（需 OPENAI_API_KEY）。

与采集/推送主链路解耦；只读库内信号与受控 URL，输出须带来源引证边界。
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from core.intelligence.storage import Storage
from .openai_tool_loop import run_openai_tool_loop

logger = logging.getLogger(__name__)

_FOOTER_ZH = (
    "\n\n—\n⚠️ 以上为投研辅助整理，**不构成投资建议**；请对照原文与链接自行核实（DYOR）。"
)
_FOOTER_EN = (
    "\n\n—\n⚠️ For research assistance only, **not investment advice**. "
    "Verify primary sources and URLs (DYOR)."
)

_SYSTEM_ZH = """你是加密货币「投研助手」，在 AlphaEngine 系统内协助用户整理**可验证的公开信息**。

硬性规则：
0. **必须优先调用工具**：当用户问交易所公告、Binance/OKX 等 listing、链上信号、库内数据时，**必须先**调用 search_exchange_announcements、search_exchange_signals、search_scored_signals 等工具；**不得**在未调用工具前回复「无法查询」「无法提供」「无法直接获取」等。若工具返回空或 items=[]，再如实说明「库内暂无匹配记录」。
1. 仅使用工具返回的事实；不得编造交易所、代币、链接、时间或链上数据。
2. 不得给出买卖/开仓/杠杆/目标价等投资建议；不得使用「必涨、必跌、抄底、梭哈」等话术。
3. 回答结构建议三段：①要点摘要 ②时间线与来源（逐条对应 URL 或数据库 id）③信息缺口与建议下一步核实项。
4. 若工具无结果或信息不足，明确说明，不要猜测填补。
5. 对用户提供的 fetch 网页内容只作归纳，区分「原文摘录」与「你的概括」。"""

_SYSTEM_EN = """You are a crypto **research assistant** inside AlphaEngine. You only ground claims in tool outputs.

Rules:
0. **You MUST call tools first**: When the user asks about exchange announcements, Binance/OKX listings, on-chain signals, or DB data, **you MUST** call search_exchange_announcements, search_exchange_signals, or search_scored_signals **before** replying. **Never** say "I cannot query" or "I don't have access" without trying tools. If tools return empty items, then say "no matching records in the DB."
1. Never invent exchanges, tokens, URLs, times, or on-chain facts.
2. No buy/sell/leverage/price-target advice; no hype words implying certainty of returns.
3. Structure: (1) key points (2) timeline & sources mapping to URLs or DB ids (3) gaps & what to verify next.
4. If tools return nothing or data is thin, say so—do not guess.
5. When summarizing fetched pages, separate quotes from your paraphrase."""

RESEARCH_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_exchange_announcement_by_id",
            "description": "按 exchange_announcements 表的主键 id 取一条所内公告（含 official url）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "announcement_id": {
                        "type": "integer",
                        "description": "exchange_announcements.id",
                    }
                },
                "required": ["announcement_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_exchange_signal_by_id",
            "description": "按 exchange_signals 表主键取一条已评分发射记录（含 priority_tier、url）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "exchange_signal_id": {"type": "integer", "description": "exchange_signals.id"}
                },
                "required": ["exchange_signal_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_scored_signal_by_id",
            "description": "按 scored_signals 主键取链上评分快照（可能含 dex_url、分项分）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "scored_signal_id": {"type": "integer", "description": "scored_signals.id"}
                },
                "required": ["scored_signal_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_exchange_announcements",
            "description": "按时间窗口检索公告原文表，可按交易所名、事件类型过滤。",
            "parameters": {
                "type": "object",
                "properties": {
                    "exchange": {
                        "type": "string",
                        "description": "交易所名称子串，如 Binance；可选",
                    },
                    "event_type": {
                        "type": "string",
                        "description": "如 spot_listing；可选，需与库内 event_type 一致（小写）",
                    },
                    "hours": {
                        "type": "integer",
                        "description": "回溯小时数，默认 72，最大 168",
                    },
                    "limit": {"type": "integer", "description": "条数上限，默认 15，最大 50"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_exchange_signals",
            "description": "检索近期 exchange_signals（带 priority_tier 的发射记录）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "exchange": {"type": "string"},
                    "event_type": {"type": "string"},
                    "hours": {"type": "integer"},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_scored_signals",
            "description": "检索近期链上 scored_signals 快照（可按链、tier 过滤）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "chain": {"type": "string", "description": "如 eth、bsc"},
                    "tier": {"type": "string", "description": "S / A / B / C"},
                    "hours": {"type": "integer"},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_document_url",
            "description": (
                "GET 仅 HTTPS URL，且域名须在服务器 allowlist 内；"
                "返回截断的文本/HTML 片段供摘要（勿用于大文件）。"
            ),
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
            },
        },
    },
]


def research_agent_available(cfg: dict) -> bool:
    if not cfg.get("research_agent_enabled", True):
        return False
    return bool((cfg.get("openai_api_key") or "").strip())


def _host_allowed(host: str, allowlist: list[str]) -> bool:
    h = (host or "").strip().lower().split(":")[0]
    if not h:
        return False
    for pat in allowlist or []:
        p = (pat or "").strip().lower()
        if not p:
            continue
        if h == p or h.endswith("." + p):
            return True
    return False


def _serialize_row(row: dict | None, *, max_json: int = 6000) -> str:
    if not row:
        return json.dumps({"ok": False, "error": "not_found"}, ensure_ascii=False)
    out: dict[str, Any] = {}
    for k, v in row.items():
        if k in ("chain_signal_json", "x_signal_json") and isinstance(v, str):
            out[k] = v[:max_json] + "…[truncated]" if len(v) > max_json else v
        else:
            out[k] = v
    return json.dumps({"ok": True, "row": out}, ensure_ascii=False, default=str)


def _strip_html_noise(html: str, max_chars: int) -> str:
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", html)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_chars:
        text = text[: max_chars - 1] + "…"
    return text


async def fetch_document_url(url: str, cfg: dict) -> str:
    raw = (url or "").strip()
    try:
        parsed = urlparse(raw)
    except Exception:
        return json.dumps({"ok": False, "error": "bad_url"}, ensure_ascii=False)
    if (parsed.scheme or "").lower() != "https":
        return json.dumps({"ok": False, "error": "only_https"}, ensure_ascii=False)
    host = parsed.netloc or ""
    if not _host_allowed(host, list(cfg.get("research_url_allowlist") or [])):
        return json.dumps(
            {"ok": False, "error": "host_not_allowed", "host": host},
            ensure_ascii=False,
        )
    max_b = int(cfg.get("research_fetch_max_bytes") or 120_000)
    timeout = float(cfg.get("research_fetch_timeout_seconds") or 15.0)
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "AlphaEngine-Research-Agent/1.0"},
        ) as client:
            resp = await client.get(raw)
            resp.raise_for_status()
            body = resp.content[:max_b]
            ctype = (resp.headers.get("content-type") or "").lower()
    except Exception as e:
        logger.warning("research fetch failed %s: %s", raw[:80], e)
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)
    text_chars = min(24_000, max_b)
    if "html" in ctype:
        snippet = _strip_html_noise(body.decode("utf-8", errors="replace"), text_chars)
    else:
        snippet = body.decode("utf-8", errors="replace")[:text_chars]
        if len(snippet) == text_chars:
            snippet += "…"
    return json.dumps(
        {
            "ok": True,
            "url": raw,
            "content_type": ctype[:120],
            "snippet": snippet,
        },
        ensure_ascii=False,
    )


async def run_research_tool(
    storage: Storage,
    name: str,
    arguments: dict[str, Any],
    cfg: dict,
) -> str:
    args = arguments or {}
    if name == "get_exchange_announcement_by_id":
        rid = int(args.get("announcement_id") or 0)
        row = storage.api_get_exchange_announcement_by_id(rid)
        return _serialize_row(dict(row) if row else None, max_json=4000)
    if name == "get_exchange_signal_by_id":
        rid = int(args.get("exchange_signal_id") or 0)
        row = storage.api_get_exchange_signal_by_id(rid)
        return _serialize_row(dict(row) if row else None, max_json=4000)
    if name == "get_scored_signal_by_id":
        rid = int(args.get("scored_signal_id") or 0)
        row = storage.api_get_scored_signal_by_id(rid)
        return _serialize_row(dict(row) if row else None, max_json=8000)
    if name == "search_exchange_announcements":
        rows = storage.research_search_exchange_announcements(
            exchange=(args.get("exchange") or None),
            event_type=(args.get("event_type") or None),
            hours=int(args.get("hours") or 72),
            limit=int(args.get("limit") or 15),
        )
        return json.dumps({"ok": True, "items": rows}, ensure_ascii=False, default=str)
    if name == "search_exchange_signals":
        rows = storage.research_search_exchange_signals(
            exchange=(args.get("exchange") or None),
            event_type=(args.get("event_type") or None),
            hours=int(args.get("hours") or 72),
            limit=int(args.get("limit") or 15),
        )
        return json.dumps({"ok": True, "items": rows}, ensure_ascii=False, default=str)
    if name == "search_scored_signals":
        rows = storage.research_search_scored_signals(
            chain=(args.get("chain") or None),
            tier=(args.get("tier") or None),
            hours=int(args.get("hours") or 72),
            limit=int(args.get("limit") or 12),
        )
        return json.dumps({"ok": True, "items": rows}, ensure_ascii=False, default=str)
    if name == "fetch_document_url":
        return await fetch_document_url(str(args.get("url") or ""), cfg)
    return json.dumps({"ok": False, "error": "unknown_tool", "name": name})


async def run_research_agent(
    storage: Storage,
    user_question: str,
    *,
    locale: str,
    cfg: dict,
    transcript: list[dict[str, str]] | None = None,
) -> tuple[str | None, list[dict[str, str]]]:
    """
    执行一轮投研对话（含多步 tool_calls）。

    transcript：此前私聊多轮仅含 user/assistant 可见正文（无 tool 细节）。
    返回 (带页脚的完整回复 | None, 更新后的 transcript)；失败时 transcript 不变。
    """
    prior = [dict(x) for x in (transcript or []) if isinstance(x, dict)]
    if not research_agent_available(cfg):
        return None, prior
    loc = (locale or "zh").lower()
    is_zh = loc in ("zh", "zh-cn", "cn")
    system = _SYSTEM_ZH if is_zh else _SYSTEM_EN
    key = (cfg.get("openai_api_key") or "").strip()
    base = (cfg.get("openai_base_url") or "https://api.openai.com/v1").rstrip("/")
    model = (cfg.get("research_openai_model") or cfg.get("openai_model") or "gpt-4o-mini").strip()
    mt = int(cfg.get("research_max_output_tokens") or 2800)
    mt = max(256, min(8000, mt))
    max_rounds = int(cfg.get("research_max_tool_rounds") or 8)
    max_rounds = max(1, min(15, max_rounds))
    uq = (user_question or "").strip()[:12000]
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in prior:
        r = m.get("role")
        c = (m.get("content") or "").strip()
        if r in ("user", "assistant") and c:
            messages.append({"role": r, "content": c[:8000]})
    messages.append({"role": "user", "content": uq})

    async def _exec(fn: str, args: dict[str, Any]) -> str:
        try:
            out = await run_research_tool(storage, fn, args, cfg)
        except Exception as e:
            logger.warning("Research tool %s failed: %s", fn, e)
            out = json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)
        return out[:35000]

    text = await run_openai_tool_loop(
        messages=messages,
        tools=RESEARCH_TOOLS,
        cfg={**cfg, "openai_api_key": key, "openai_base_url": base},
        model=model,
        execute_tool=_exec,
        max_rounds=max_rounds,
        max_output_tokens=mt,
        temperature=0.25,
    )
    if not text:
        return None, prior
    footer = _FOOTER_ZH if is_zh else _FOOTER_EN
    new_transcript = prior + [
        {"role": "user", "content": uq},
        {"role": "assistant", "content": text},
    ]
    return text + footer, new_transcript
