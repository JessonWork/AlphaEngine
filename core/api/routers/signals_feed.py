"""只读 feed：公告、各表信号、PRD §5 统一信号列表。"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request

from ..unified_signals import (
    collect_unified_signals,
    finalize_unified_from_engine,
    finalize_unified_from_scored,
    unified_signal_item_by_public_id,
)
from ..v1_envelope import v1_item, v1_items
from ...intelligence.storage import Storage

router = APIRouter(tags=["signals-feed"])


@router.get("/v1/announcements")
def list_announcements(
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    url: str | None = Query(
        None,
        description="若传入非空则按公告 URL 精确查单条，返回 {\"item\"}；忽略游标",
    ),
):
    st: Storage = request.app.state.storage
    if url is not None:
        raw = url.strip()
        if not raw:
            raise HTTPException(
                status_code=400,
                detail="url query must not be empty when provided",
            )
        row = st.api_get_announcement_by_url(raw)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    return v1_items(
        st.api_list_announcements(after_id=after_id, limit=limit)
    )


@router.get("/v1/exchange_signals")
def list_exchange_signals(
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    announcement_id: int | None = Query(
        None,
        description="传入则按 exchange_announcements.id 查单条发射记录，返回 {\"item\"}",
    ),
):
    st: Storage = request.app.state.storage
    if announcement_id is not None:
        if announcement_id < 1:
            raise HTTPException(
                status_code=400,
                detail="announcement_id must be >= 1",
            )
        row = st.api_get_exchange_signal_by_announcement_id(announcement_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    return v1_items(
        st.api_list_exchange_signals(after_id=after_id, limit=limit)
    )


@router.get("/v1/chain_signals")
def list_chain_signals(
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    scored_signal_id: int | None = Query(
        None,
        description="传入则按 scored_signals.id 查单条发射记录，返回 {\"item\"}",
    ),
    signal_id: str | None = Query(
        None,
        description=(
            "按 chain_signals.public_signal_id（发射行 ULID）查单条，返回 {\"item\"}；"
            "与 scored_signal_id 互斥"
        ),
        max_length=64,
    ),
):
    st: Storage = request.app.state.storage
    sid_ulid = (signal_id or "").strip()
    if sid_ulid and scored_signal_id is not None:
        raise HTTPException(
            status_code=400,
            detail="use only one of signal_id, scored_signal_id",
        )
    if sid_ulid:
        row = st.api_get_chain_signal_by_public_id(sid_ulid)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    if scored_signal_id is not None:
        if scored_signal_id < 1:
            raise HTTPException(
                status_code=400,
                detail="scored_signal_id must be >= 1",
            )
        row = st.api_get_chain_signal_by_scored_signal_id(scored_signal_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    return v1_items(
        st.api_list_chain_signals(after_id=after_id, limit=limit)
    )


@router.get("/v1/scored_signals")
def list_scored_signals(
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    scored_signal_id: int | None = Query(
        None,
        description="传入则按 scored_signals.id 查单条，返回 {\"item\"}",
    ),
    chain: str | None = Query(
        None, description="与 token_address 同时传则单条查询，忽略游标分页"
    ),
    token_address: str | None = Query(None, description="合约地址"),
    address: str | None = Query(
        None, description="与 token_address 等价（任选其一）"
    ),
):
    st: Storage = request.app.state.storage
    if scored_signal_id is not None:
        if scored_signal_id < 1:
            raise HTTPException(
                status_code=400,
                detail="scored_signal_id must be >= 1",
            )
        row = st.api_get_scored_signal_by_id(scored_signal_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    ch = (chain or "").strip()
    ta = (token_address or address or "").strip()
    if ch or ta:
        if not ch or not ta:
            raise HTTPException(
                status_code=400,
                detail="Lookup requires both chain and token_address (or address)",
            )
        row = st.api_get_scored_signal_by_token(
            chain=ch, token_address=ta
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    return v1_items(
        st.api_list_scored_signals(after_id=after_id, limit=limit)
    )


@router.get("/v1/engine_signals")
def list_engine_signals(
    request: Request,
    after_id: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    engine_signal_id: int | None = Query(
        None,
        description="传入则按 engine_signals.id 查单条，返回 {\"item\"}",
    ),
):
    st: Storage = request.app.state.storage
    if engine_signal_id is not None:
        if engine_signal_id < 1:
            raise HTTPException(
                status_code=400,
                detail="engine_signal_id must be >= 1",
            )
        row = st.api_get_engine_signal_by_id(engine_signal_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(row)
    return v1_items(
        st.api_list_engine_signals(after_id=after_id, limit=limit)
    )


@router.get("/v1/signals/{source}/{row_id}")
def get_unified_signal(
    request: Request,
    source: Literal["scored", "engine"],
    row_id: int,
):
    """统一视图单条：与列表项同形（`source` 对应 `source_table` 前缀）。"""
    if row_id < 1:
        raise HTTPException(
            status_code=400,
            detail="row_id must be >= 1",
        )
    st: Storage = request.app.state.storage
    if source == "scored":
        row = st.api_get_scored_signal_by_id(row_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        unified = finalize_unified_from_scored(st, row)
    else:
        row = st.api_get_engine_signal_by_id(row_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        unified = finalize_unified_from_engine(st, row)
    unified.pop("_sort_ts", None)
    return v1_item(unified)


@router.get("/v1/signals")
def list_unified_signals(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    feed: str = Query(
        "all",
        description="all=链上+引擎合并；chain=仅 scored_signals；exchange=仅 engine_signals",
    ),
    chain: str | None = Query(
        None,
        description="仅在 feed=all 或 chain 时生效：按链精确匹配（大小写不敏感）",
    ),
    signal_id: str | None = Query(
        None,
        description=(
            "PRD §5：按持久化 ULID（`public_signal_id`）查单条，返回 `{\"schema_version\",\"item\"}`；"
            "与 `feed`/`limit`/`chain` 互斥（传此参数时后三者忽略）。先匹配 scored_signals，再 engine_signals"
        ),
        max_length=64,
    ),
):
    st: Storage = request.app.state.storage
    sid = (signal_id or "").strip()
    if sid:
        item = unified_signal_item_by_public_id(st, sid)
        if item is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(item)
    fd = (feed or "all").strip().lower()
    ch = (chain or "").strip() or None
    rows = collect_unified_signals(st, limit=limit, feed=fd, chain=ch)
    return v1_items(rows)
