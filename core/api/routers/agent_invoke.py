"""POST /agent/invoke（stub + chat）。"""
from __future__ import annotations

import logging
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, Request

from ..agent_invoke_handlers import (
    AgentInvokeBody,
    enforce_agent_turn_quota,
    run_agent_chat_router,
    run_agent_stub_router,
)
from ..api_auth import _client_token_from_headers
from ...foundation.config import get_config
from ...intelligence.storage import Storage

logger = logging.getLogger(__name__)

router = APIRouter(tags=["agent"])


@router.post("/agent/invoke")
async def agent_invoke(
    request: Request,
    body: AgentInvokeBody,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
):
    st: Storage = request.app.state.storage
    token = _client_token_from_headers(authorization, x_api_key)
    if not token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    turn_label = (
        "chat:platform"
        if body.mode == "chat"
        else (body.tool or "").strip()
    )
    enforce_agent_turn_quota(st, token, tool=turn_label)
    cfg = get_config()
    turn_id = str(uuid.uuid4())
    if body.mode == "chat":
        out = await run_agent_chat_router(st, body, cfg)
    else:
        out = run_agent_stub_router(st, body)
    n_results = len(out.get("tool_results") or [])
    audit: dict[str, Any] = {
        "agent_turn_id": turn_id,
        "mode": body.mode,
        "route": out["route"],
        "tool_results_count": n_results,
    }
    if body.mode == "chat":
        audit["chat_messages_received"] = len(body.messages or [])
    else:
        audit["stub_tool"] = (body.tool or "").strip()
    logger.info(
        "agent.invoke turn_id=%s mode=%s route=%s quota_label=%s tool_results=%s",
        turn_id,
        body.mode,
        out["route"],
        turn_label,
        n_results,
    )
    out["audit"] = audit
    return out
