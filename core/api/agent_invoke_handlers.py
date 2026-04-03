"""POST /agent/invoke：stub/chat 分支与计费配额。"""
from __future__ import annotations

import logging
import os
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

from .platform_agent_tools import (
    _tool_list_feature_definitions,
    _tool_search_signals,
    _tool_submit_backtest,
    platform_tool_dispatch,
)
from .v1_envelope import API_SCHEMA_VERSION
from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)

_MAX_AGENT_CHAT_MESSAGES_IN_REQUEST = 48


def _last_agent_chat_turn_is_user(raw: list[Any]) -> bool:
    """与平台 normalize 一致：最后一个含正文的 user/assistant 必须是 user。"""
    for m in reversed(raw):
        if not isinstance(m, dict):
            continue
        r = m.get("role")
        if r not in ("user", "assistant"):
            continue
        c = m.get("content")
        text = (c if isinstance(c, str) else str(c or "")).strip()
        if not text:
            continue
        return r == "user"
    return False


class AgentInvokeBody(BaseModel):
    """Agent 请求：`stub` = 单工具直连；`chat` = 平台 Harness 多轮工具（需 OPENAI_API_KEY）。"""

    mode: Literal["stub", "chat"] = Field(
        default="stub",
        description="stub：必填 tool；chat：必填 messages，走 LLM + 平台工具",
    )
    tool: str = Field(
        default="",
        max_length=64,
        description="stub：search_signals | list_feature_definitions | submit_backtest",
    )
    arguments: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "search_signals: limit, feed(all|chain|exchange), chain（可选）；"
            "或 signal_id（ULID，等同 GET /v1/signals?signal_id=，返回 item envelope）；"
            "list_feature_definitions: 可为空对象；"
            "submit_backtest: strategy_id, strategy_version（可选）, "
            "feature_manifest_hash（与 POST /v1/backtests 一致）"
        ),
    )
    messages: list[dict[str, Any]] = Field(
        default_factory=list,
        description="chat：OpenAI Chat 风格 history（role: user|assistant）；stub 忽略",
    )
    locale: str = Field(
        default="en",
        max_length=16,
        description="chat：system 语言倾向，zh 或 en",
    )

    @model_validator(mode="after")
    def _validate_mode(self) -> AgentInvokeBody:
        if self.mode == "stub":
            if not (self.tool or "").strip():
                raise ValueError("stub mode requires non-empty `tool`")
        else:
            if not self.messages or not isinstance(self.messages, list):
                raise ValueError("chat mode requires non-empty `messages` array")
            if len(self.messages) > _MAX_AGENT_CHAT_MESSAGES_IN_REQUEST:
                raise ValueError(
                    f"chat mode allows at most {_MAX_AGENT_CHAT_MESSAGES_IN_REQUEST} "
                    "messages in `messages`"
                )
            if not _last_agent_chat_turn_is_user(self.messages):
                raise ValueError(
                    "chat mode requires the latest conversational turn to be from "
                    "the user (non-empty `content`)"
                )
        return self


async def run_agent_chat_router(st: Storage, body: AgentInvokeBody, cfg: dict) -> dict:
    from harness.runtime.agent.platform_agent import (
        platform_agent_available,
        run_platform_agent_chat,
    )

    if not platform_agent_available(cfg):
        raise HTTPException(
            status_code=503,
            detail="Platform agent unavailable (OPENAI_API_KEY and SIGNALX_PLATFORM_AGENT required)",
        )
    text, tool_results = await run_platform_agent_chat(
        st,
        messages=list(body.messages),
        cfg=cfg,
        locale=body.locale,
        dispatch=platform_tool_dispatch,
    )
    if not text:
        raise HTTPException(
            status_code=502,
            detail="Platform agent failed or returned empty response",
        )
    return {
        "schema_version": API_SCHEMA_VERSION,
        "route": "chat:platform",
        "assistant": {"role": "assistant", "content": text},
        "tool_results": tool_results,
    }


def run_agent_stub_router(st: Storage, body: AgentInvokeBody) -> dict:
    tool = (body.tool or "").strip()
    if tool == "search_signals":
        data = _tool_search_signals(st, body.arguments)
        route = "tool:search_signals"
        tr_tool = "search_signals"
        if "item" in data:
            content = (
                "Retrieved 1 unified signal by "
                f"signal_id={body.arguments.get('signal_id')!r}."
            )
        else:
            n = len(data.get("items") or [])
            content = (
                f"Retrieved {n} unified signal(s) "
                f"(feed={body.arguments.get('feed', 'all')!r})."
            )
    elif tool == "list_feature_definitions":
        data = _tool_list_feature_definitions(body.arguments)
        n = int(data.get("count") or 0)
        route = "tool:list_feature_definitions"
        tr_tool = "list_feature_definitions"
        h = str(data.get("feature_manifest_hash") or "")
        prefix = h[:16] if len(h) >= 16 else h
        content = (
            f"Listed {n} built-in feature definition(s); "
            f"feature_manifest_hash prefix {prefix}…"
        )
    elif tool == "submit_backtest":
        data = _tool_submit_backtest(st, body.arguments)
        item = data.get("item") or {}
        rid = item.get("id")
        status = item.get("status")
        route = "tool:submit_backtest"
        tr_tool = "submit_backtest"
        content = (
            f"Backtest run id={rid!r} status={status!r} "
            f"(strategy={body.arguments.get('strategy_id')!r})."
        )
    else:
        raise HTTPException(
            status_code=400,
            detail=(
                "unknown tool; supported: search_signals, "
                "list_feature_definitions, submit_backtest"
            ),
        )
    return {
        "schema_version": API_SCHEMA_VERSION,
        "route": route,
        "assistant": {
            "role": "assistant",
            "content": content,
        },
        "tool_results": [
            {
                "tool": tr_tool,
                "ok": True,
                "data": data,
            }
        ],
    }


def agent_daily_turn_limit() -> int:
    """每 API Key 每日 Agent 轮次上限（UTC）；0 表示不启用。"""
    raw = (os.environ.get("SIGNALX_AGENT_DAILY_LIMIT_PER_KEY") or "").strip()
    if not raw:
        return 0
    try:
        v = int(raw)
    except ValueError:
        return 0
    return max(0, min(50_000, v))


def enforce_agent_turn_quota(storage: Storage, api_token: str, *, tool: str) -> None:
    lim = agent_daily_turn_limit()
    if lim <= 0:
        return
    ok, used = storage.agent_try_consume_turn(api_token, limit_per_day=lim)
    if ok:
        logger.info(
            "billing.agent_turn limit=%s used=%s tool=%s",
            lim,
            used,
            tool,
        )
    else:
        logger.info(
            "billing.agent_turn limit=%s used=%s denied=1 tool=%s",
            lim,
            used,
            tool,
        )
        raise HTTPException(
            status_code=429,
            detail="Agent daily turn limit exceeded",
            headers={"Retry-After": "86400"},
        )
