"""策略行与回测创建：供 HTTP 路由与 Agent 工具共用。"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

from .v1_envelope import v1_item
from ..analysis.backtest import backtest_row_to_api_item, run_backtest_placeholder
from ..intelligence.storage import Storage


class BacktestCreateBody(BaseModel):
    strategy_id: str = Field(min_length=1, max_length=256)
    strategy_version: int = Field(default=1, ge=1)
    feature_manifest_hash: str = Field(min_length=8, max_length=256)


def _pydantic_validation_detail(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors():
        loc = err.get("loc") or ()
        loc_s = ".".join(str(x) for x in loc)
        parts.append(f"{loc_s}: {err.get('msg', '')}")
    return "; ".join(parts) if parts else "invalid arguments"


def _strategy_row_to_api_item(row: dict[str, Any]) -> dict[str, Any]:
    """与 OpenAPI `StrategyItem` 对齐（F-04）。"""
    return {
        "strategy_id": row["strategy_id"],
        "version": int(row["version"]),
        "status": row["status"],
        "entry_expr": row["entry_expr"],
        "exit_expr": row["exit_expr"],
        "position_size": row.get("position_size") or "1",
        "owner_user_id": row.get("owner_user_id"),
        "created_at": row.get("created_at"),
    }


def _run_backtest_create_envelope(st: Storage, body: BacktestCreateBody) -> dict:
    """与 `POST /v1/backtests` 相同：`{schema_version, item}`。"""
    row_s = st.strategy_get(
        strategy_id=body.strategy_id.strip(),
        version=body.strategy_version,
    )
    if row_s is None:
        raise HTTPException(status_code=404, detail="strategy not found")
    try:
        rid = st.backtest_insert(
            strategy_id=body.strategy_id.strip(),
            strategy_version=body.strategy_version,
            feature_manifest_hash=body.feature_manifest_hash.strip(),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    run_backtest_placeholder(st, rid)
    row = st.backtest_get_by_id(rid)
    if row is None:
        raise HTTPException(status_code=500, detail="backtest row missing")
    return v1_item(backtest_row_to_api_item(row))
