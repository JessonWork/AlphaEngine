"""H-2：POST/GET /v1/harness/verification-traces。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query, Request

from harness.verification.replay_payload import (
    merge_top_level_harness_fields_into_payload,
    validate_replay_simulation_payload_if_strict,
)

from ..harness_verification_api import (
    HarnessVerificationTraceCreateBody,
    harness_trace_row_to_item,
)
from ..v1_envelope import v1_item, v1_items
from ...intelligence.storage import Storage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/harness", tags=["harness-verification"])


@router.post("/verification-traces")
def create_harness_verification_trace(
    request: Request,
    body: HarnessVerificationTraceCreateBody,
) -> dict:
    st: Storage = request.app.state.storage
    if body.intent_id is not None:
        if st.intent_get_by_id(int(body.intent_id)) is None:
            raise HTTPException(status_code=404, detail="intent not found")
    pl = merge_top_level_harness_fields_into_payload(
        body.payload if body.payload else None,
        scenario_id=body.scenario_id,
        input_ref=body.input_ref,
        case_version=body.case_version,
        artifact_uri=body.artifact_uri,
        notes=body.notes,
    )
    try:
        validate_replay_simulation_payload_if_strict(body.trace_kind, pl)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    try:
        tid = st.harness_trace_insert(
            trace_kind=body.trace_kind,
            feature_manifest_hash=body.feature_manifest_hash.strip(),
            strategy_id=body.strategy_id.strip(),
            strategy_version=int(body.strategy_version),
            intent_id=body.intent_id,
            payload=pl,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    row = st.harness_trace_get_by_id(tid)
    if row is None:
        raise HTTPException(status_code=500, detail="trace missing after insert")
    logger.info(
        "harness.trace.create id=%s kind=%s intent_id=%s",
        tid,
        body.trace_kind,
        body.intent_id,
    )
    return v1_item(harness_trace_row_to_item(row))


@router.get("/verification-traces")
def list_harness_verification_traces(
    request: Request,
    intent_id: int | None = Query(
        None,
        ge=1,
        description="按 INTENT 过滤（H-2 审计）",
    ),
    limit: int = Query(50, ge=1, le=200),
) -> dict:
    st: Storage = request.app.state.storage
    rows = st.harness_trace_list(intent_id=intent_id, limit=limit)
    return v1_items([harness_trace_row_to_item(r) for r in rows])


@router.get("/verification-traces/{trace_id}")
def get_harness_verification_trace(
    request: Request,
    trace_id: int,
) -> dict:
    if trace_id < 1:
        raise HTTPException(status_code=400, detail="trace_id must be >= 1")
    st: Storage = request.app.state.storage
    row = st.harness_trace_get_by_id(trace_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    return v1_item(harness_trace_row_to_item(row))
