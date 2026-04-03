"""策略与回测只读/创建路由。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from ..strategy_backtest_api import (
    BacktestCreateBody,
    _run_backtest_create_envelope,
    _strategy_row_to_api_item,
)
from ..v1_envelope import v1_item, v1_items
from ...analysis.backtest import backtest_row_to_api_item
from ...intelligence.storage import Storage

router = APIRouter(tags=["strategies-backtests"])


@router.get("/v1/strategies")
def list_strategies(
    request: Request,
    owner_user_id: str | None = None,
    status: str | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    st: Storage = request.app.state.storage
    rows = st.strategy_list(
        owner_user_id=owner_user_id,
        status=status,
        limit=limit,
    )
    items = [_strategy_row_to_api_item(r) for r in rows]
    return v1_items(items)


@router.get("/v1/strategies/{strategy_id}")
def get_strategy(
    request: Request,
    strategy_id: str,
    version: int = Query(1, ge=1),
):
    sid = (strategy_id or "").strip()
    if not sid:
        raise HTTPException(status_code=400, detail="strategy_id required")
    st: Storage = request.app.state.storage
    row = st.strategy_get(strategy_id=sid, version=version)
    if row is None:
        raise HTTPException(status_code=404, detail="strategy not found")
    return v1_item(_strategy_row_to_api_item(row))


@router.post("/v1/backtests")
def create_backtest(
    request: Request,
    body: BacktestCreateBody,
):
    st: Storage = request.app.state.storage
    return _run_backtest_create_envelope(st, body)


@router.get("/v1/backtests")
def list_backtests(
    request: Request,
    strategy_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
):
    st: Storage = request.app.state.storage
    rows = st.backtest_list(strategy_id=strategy_id, limit=limit)
    items = [backtest_row_to_api_item(r) for r in rows]
    return v1_items(items)


@router.get("/v1/backtests/{run_id}")
def get_backtest(
    request: Request,
    run_id: int,
):
    if run_id < 1:
        raise HTTPException(
            status_code=400,
            detail="run_id must be >= 1",
        )
    st: Storage = request.app.state.storage
    row = st.backtest_get_by_id(run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    return v1_item(backtest_row_to_api_item(row))
