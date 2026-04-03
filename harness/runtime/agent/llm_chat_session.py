"""私聊多轮 LLM 对话：在 Application.bot_data 中保存 user/assistant 文本轮次（无 tool 明细）。"""
from __future__ import annotations

from typing import Any

_STORE_KEY = "_alphaengine_llm_transcripts"


def get_llm_transcript(application: Any, chat_id: int, cfg: dict) -> list[dict[str, str]]:
    store: dict = application.bot_data.get(_STORE_KEY) or {}
    raw = store.get(chat_id)
    if not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    for m in raw:
        if not isinstance(m, dict):
            continue
        r = m.get("role")
        c = (m.get("content") or "").strip()
        if r in ("user", "assistant") and c:
            out.append({"role": str(r), "content": c})
    return _trim_transcript(out, cfg)


def set_llm_transcript(
    application: Any,
    chat_id: int,
    messages: list[dict[str, str]],
    cfg: dict,
) -> None:
    if _STORE_KEY not in application.bot_data:
        application.bot_data[_STORE_KEY] = {}
    application.bot_data[_STORE_KEY][chat_id] = _trim_transcript(
        list(messages), cfg
    )


def clear_llm_transcript(application: Any, chat_id: int) -> None:
    store = application.bot_data.get(_STORE_KEY)
    if isinstance(store, dict) and chat_id in store:
        del store[chat_id]


def _trim_transcript(
    msgs: list[dict[str, str]], cfg: dict
) -> list[dict[str, str]]:
    try:
        max_pairs = int(cfg.get("llm_chat_max_history_pairs") or 6)
    except (TypeError, ValueError):
        max_pairs = 6
    max_pairs = max(1, min(20, max_pairs))
    max_items = max_pairs * 2
    if len(msgs) > max_items:
        msgs = msgs[-max_items:]
    clipped: list[dict[str, str]] = []
    for m in msgs:
        r = m.get("role", "")
        c = (m.get("content") or "").strip()
        if not c:
            continue
        clipped.append({"role": r, "content": c[:8000]})
    return clipped
