"""
HTTP `/agent/invoke` 平台 Harness：信号检索、特征清单、回测提交（不向模型暴露执行/下单工具）。
"""
from __future__ import annotations

import json
from typing import Any

from core.intelligence.storage import Storage
from .openai_tool_loop import run_openai_tool_loop

PLATFORM_SYSTEM_EN = """You are the **AlphaEngine** **platform assistant**. You answer using **only** tool outputs about unified signals, built-in feature definitions, and backtest job submission.

Hard rules:
1. Prefer calling tools for questions about signals, listings feed, features, or backtests. If tools return empty items, say so—do not invent rows, URLs, or metrics.
2. `submit_backtest` starts a server-side backtest run; requires a real `strategy_id` and `feature_manifest_hash` (same constraints as POST /v1/backtests).
3. No personalized investment advice, no buy/sell instructions, no price targets, no guarantees.
4. Ground every factual claim in tool JSON; if a tool errors, summarize the error and what the user can fix."""

PLATFORM_SYSTEM_ZH = """你是 **AlphaEngine 平台助手**，仅依据**工具返回**答复统一信号、内置特征定义与回测任务提交相关的问题。

硬性规则：
1. 涉及信号、机会流、特征或回测时**优先调用工具**；若工具返回空 items，如实说明，**不得**编造记录、链接或指标。
2. `submit_backtest` 会提交服务端回测任务；须提供真实 `strategy_id` 与 `feature_manifest_hash`（与 POST /v1/backtests 一致）。
3. 不提供个性化投资建议、买卖指令、目标价或收益承诺。
4. 事实须可追溯到工具 JSON；若工具报错，简要说明原因与可修正点。"""

PLATFORM_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_signals",
            "description": (
                "检索统一信号列表（链上 scored + 所内 engine，按 feed 聚合）；"
                "或传 signal_id（ULID / public_signal_id）拉单条，与 GET /v1/signals?signal_id= 一致。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "signal_id": {
                        "type": "string",
                        "description": "若设置则按 ULID 返回单条 item（忽略 limit/feed/chain）",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "1～200，默认 50",
                    },
                    "feed": {
                        "type": "string",
                        "enum": ["all", "chain", "exchange"],
                        "description": "all | chain | exchange",
                    },
                    "chain": {
                        "type": "string",
                        "description": "feed=chain 或 all 时按链过滤，如 eth；可选",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_feature_definitions",
            "description": "列出内置特征定义与 feature_manifest_hash（与 stub 一致）。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_backtest",
            "description": "提交回测任务（与 stub submit_backtest / POST /v1/backtests 一致）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "strategy_id": {"type": "string"},
                    "strategy_version": {
                        "type": "integer",
                        "description": "默认 1",
                    },
                    "feature_manifest_hash": {
                        "type": "string",
                        "description": "与 POST /v1/backtests 长度要求一致",
                    },
                },
                "required": ["strategy_id", "feature_manifest_hash"],
            },
        },
    },
]


def platform_agent_available(cfg: dict) -> bool:
    if not cfg.get("platform_agent_enabled", True):
        return False
    return bool((cfg.get("openai_api_key") or "").strip())


def _normalize_chat_messages(raw: list[dict[str, Any]], *, max_turns: int = 20) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in raw[-max_turns:]:
        if not isinstance(m, dict):
            continue
        r = m.get("role")
        c = m.get("content")
        if r not in ("user", "assistant"):
            continue
        text = (c if isinstance(c, str) else str(c or "")).strip()
        if not text:
            continue
        out.append({"role": r, "content": text[:8000]})
    return out


async def run_platform_agent_chat(
    storage: Storage,
    *,
    messages: list[dict[str, Any]],
    cfg: dict,
    locale: str = "en",
    dispatch: Any,
) -> tuple[str | None, list[dict[str, Any]]]:
    """
    dispatch(storage, tool_name, args) -> tuple[bool, dict]  （ok, data_payload）
    data_payload 在 ok 时为工具信封 dict；失败时为 {"error": str, ...}
    """
    tool_results: list[dict[str, Any]] = []

    def _record(name: str, args: dict[str, Any], ok: bool, data: dict[str, Any]) -> None:
        tool_results.append(
            {
                "tool": name,
                "ok": ok,
                "data": data,
            }
        )

    async def _execute(name: str, args: dict[str, Any]) -> str:
        ok, payload = dispatch(storage, name, args)
        _record(name, args, ok, payload)
        return json.dumps({"ok": ok, "result": payload}, ensure_ascii=False, default=str)[
            :35000
        ]

    loc = (locale or "en").lower()
    system = PLATFORM_SYSTEM_ZH if loc in ("zh", "zh-cn", "cn") else PLATFORM_SYSTEM_EN
    chat_msgs = _normalize_chat_messages(messages)
    if not chat_msgs or chat_msgs[-1].get("role") != "user":
        return None, tool_results

    llm_messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    llm_messages.extend(chat_msgs)

    model = (
        (cfg.get("platform_openai_model") or cfg.get("research_openai_model") or cfg.get("openai_model") or "gpt-4o-mini")
        .strip()
    )
    max_r = int(cfg.get("research_max_tool_rounds") or 8)
    max_r = max(1, min(15, max_r))
    max_tokens = int(cfg.get("research_max_output_tokens") or 2800)
    max_tokens = max(256, min(8000, max_tokens))

    text = await run_openai_tool_loop(
        messages=llm_messages,
        tools=PLATFORM_TOOLS,
        cfg=cfg,
        model=model,
        execute_tool=_execute,
        max_rounds=max_r,
        max_output_tokens=max_tokens,
        temperature=0.25,
    )
    return text, tool_results
