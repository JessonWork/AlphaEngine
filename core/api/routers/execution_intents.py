"""T-060：POST/GET /v1/execution/intents*."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException, Query, Request

from ..execution_intent_api import (
    ExecutionIntentCreateBody,
    ExecutionIntentTransitionBody,
    h1_require_trace_on_confirm,
    intent_row_to_api_item,
    maybe_log_dry_run_submit_after_intent_confirmed,
)
from ...foundation.config import get_config
from ..v1_envelope import v1_item, v1_items
from ...intelligence.storage import Storage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/execution", tags=["execution-intents"])


@router.post("/intents")
def create_execution_intent(
    request: Request,
    body: ExecutionIntentCreateBody,
) -> dict:
    st: Storage = request.app.state.storage
    try:
        rj = json.dumps(body.risk_checks_passed, ensure_ascii=False)
        iid = st.intent_create(
            user_id=body.user_id.strip(),
            exchange=body.exchange.strip(),
            symbol=body.symbol.strip(),
            side=body.side,
            quantity=body.quantity.strip(),
            risk_checks_json=rj,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    row = st.intent_get_by_id(iid)
    if row is None:
        raise HTTPException(status_code=500, detail="intent missing after insert")
    logger.info("execution.intent.create id=%s user_id=%s", iid, body.user_id)
    return v1_item(intent_row_to_api_item(row))


@router.get("/intents")
def list_execution_intents(
    request: Request,
    user_id: str | None = None,
    state: str | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> dict:
    st: Storage = request.app.state.storage
    rows = st.intent_list(user_id=user_id, state=state, limit=limit)
    items = [intent_row_to_api_item(r) for r in rows]
    return v1_items(items)


@router.get("/intents/{intent_id}")
def get_execution_intent(
    request: Request,
    intent_id: int,
) -> dict:
    if intent_id < 1:
        raise HTTPException(status_code=400, detail="intent_id must be >= 1")
    st: Storage = request.app.state.storage
    row = st.intent_get_by_id(intent_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    return v1_item(intent_row_to_api_item(row))


@router.get("/intents/{intent_id}/execution-plan")
def get_intent_execution_plan(
    request: Request,
    intent_id: int,
) -> dict:
    if intent_id < 1:
        raise HTTPException(
            status_code=400, detail="intent_id must be >= 1"
        )
    st: Storage = request.app.state.storage
    if st.intent_get_by_id(intent_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    pl = st.execution_plan_get_for_intent(intent_id)
    if pl is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "execution plan not found; call transition with "
                "mark_execution_planned first"
            ),
        )
    return v1_item(pl)


@router.get("/intents/{intent_id}/order-legs")
def list_intent_order_legs(
    request: Request,
    intent_id: int,
) -> dict:
    if intent_id < 1:
        raise HTTPException(
            status_code=400, detail="intent_id must be >= 1"
        )
    st: Storage = request.app.state.storage
    if st.intent_get_by_id(intent_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    legs = st.oms_legs_list_for_intent(intent_id)
    return v1_items(legs)


@router.get("/intents/{intent_id}/outcome")
def get_intent_execution_outcome(
    request: Request,
    intent_id: int,
) -> dict:
    if intent_id < 1:
        raise HTTPException(
            status_code=400, detail="intent_id must be >= 1"
        )
    st: Storage = request.app.state.storage
    if st.intent_get_by_id(intent_id) is None:
        raise HTTPException(status_code=404, detail="Not found")
    oc = st.execution_outcome_get_for_intent(intent_id)
    if oc is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "execution outcome not found; available after "
                "finish_execution or abort_execution"
            ),
        )
    return v1_item(oc)


@router.post("/intents/{intent_id}/transition")
def transition_execution_intent(
    request: Request,
    intent_id: int,
    body: ExecutionIntentTransitionBody,
) -> dict:
    if intent_id < 1:
        raise HTTPException(status_code=400, detail="intent_id must be >= 1")
    st: Storage = request.app.state.storage
    act = (body.action or "").strip().lower()
    if act == "confirm" and h1_require_trace_on_confirm():
        if st.harness_trace_count_for_intent(intent_id) < 1:
            raise HTTPException(
                status_code=400,
                detail=(
                    "H-1: at least one harness verification trace "
                    "linked to this intent is required before confirm"
                ),
            )
    if act == "start_execution":
        if st.execution_plan_get_for_intent(intent_id) is None:
            raise HTTPException(
                status_code=400,
                detail=(
                    "execution plan required before start_execution; "
                    "call mark_execution_planned first"
                ),
            )
    try:
        row = st.intent_apply_action(intent_id, body.action)
    except ValueError as e:
        msg = str(e)
        code = 404 if "not found" in msg else 400
        raise HTTPException(status_code=code, detail=msg) from e
    row = maybe_log_dry_run_submit_after_intent_confirmed(st, row)
    try:
        from ...flows.intent_execution import (
            sync_execution_plan_after_intent_transition,
        )

        sync_execution_plan_after_intent_transition(
            st, row, action=body.action, cfg=get_config()
        )
    except Exception as exc:
        logger.warning(
            "execution.plan.persist failed intent_id=%s: %s",
            intent_id,
            exc,
            exc_info=True,
        )
    try:
        from ...flows.oms_sync import (
            sync_order_legs_after_start_execution,
            sync_order_legs_on_terminal_transition,
        )

        sync_order_legs_after_start_execution(st, row, action=body.action)
        sync_order_legs_on_terminal_transition(st, row, action=body.action)
    except Exception as exc:
        logger.warning(
            "oms.legs.sync failed intent_id=%s: %s",
            intent_id,
            exc,
            exc_info=True,
        )
    logger.info(
        "execution.intent.transition id=%s action=%s state=%s",
        intent_id,
        body.action,
        row.get("state"),
    )
    return v1_item(intent_row_to_api_item(row))
