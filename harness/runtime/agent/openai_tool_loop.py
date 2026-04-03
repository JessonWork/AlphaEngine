"""OpenAI Chat Completions 多轮 tool_calls 循环（通用 Harness 内核）。"""
from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

logger = logging.getLogger(__name__)


async def run_openai_tool_loop(
    *,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    cfg: dict,
    model: str,
    execute_tool: Callable[[str, dict[str, Any]], Awaitable[str]],
    max_rounds: int = 8,
    max_output_tokens: int = 2800,
    temperature: float = 0.25,
    tool_output_max_chars: int = 35000,
    after_tool: Callable[[str, dict[str, Any], str], None] | None = None,
) -> str | None:
    """
    驱动 Think–Act–Observe 式循环直到模型返回无 tool_calls 的正文。

    messages 须已含 system（若需要）与对话历史；本函数会原地追加 assistant/tool 消息。
    after_tool(name, args, content_str) 在每个 tool 消息写入后调用（content 为写入 messages 的字符串）。
    """
    key = (cfg.get("openai_api_key") or "").strip()
    if not key:
        return None
    base = (cfg.get("openai_base_url") or "https://api.openai.com/v1").rstrip("/")
    timeout = float(cfg.get("llm_timeout_seconds") or 60.0) + 45.0
    url = f"{base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    mt = max(256, min(8000, int(max_output_tokens)))
    rounds = max(1, min(15, int(max_rounds)))

    for _ in range(rounds):
        payload: dict[str, Any] = {
            "model": model.strip(),
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": temperature,
            "max_tokens": mt,
        }
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception as e:
            logger.warning("OpenAI tool loop chat failed: %s", e)
            return None
        msg = data["choices"][0]["message"]
        tool_calls = msg.get("tool_calls")
        if tool_calls:
            messages.append(
                {
                    "role": "assistant",
                    "content": msg.get("content"),
                    "tool_calls": tool_calls,
                }
            )
            for tc in tool_calls:
                fn = (tc.get("function") or {}).get("name") or ""
                raw_args = (tc.get("function") or {}).get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else {}
                except json.JSONDecodeError:
                    args = {}
                tid = tc.get("id") or ""
                try:
                    out = await execute_tool(fn, args if isinstance(args, dict) else {})
                except Exception as e:
                    logger.warning("Tool %s failed: %s", fn, e)
                    out = json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)
                clipped = out[:tool_output_max_chars]
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tid,
                        "content": clipped,
                    }
                )
                if after_tool is not None:
                    after_tool(fn, args if isinstance(args, dict) else {}, clipped)
            continue
        text = (msg.get("content") or "").strip()
        if not text:
            return None
        return text
    logger.warning("OpenAI tool loop exceeded max_rounds=%s", rounds)
    return None
