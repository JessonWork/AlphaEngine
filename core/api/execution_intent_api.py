"""T-060：执行 INTENT 的 Pydantic 模型、行映射与 H-1 / 运维钩子。"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)


class ExecutionIntentCreateBody(BaseModel):
    """半自动下单 INTENT（T-060）；不改变 `live_trading_allowed()` 默认。"""
    user_id: str = Field(min_length=1, max_length=256)
    exchange: str = Field(min_length=1, max_length=64)
    symbol: str = Field(min_length=1, max_length=64)
    side: str = Field(min_length=3, max_length=4)
    quantity: str = Field(min_length=1, max_length=64)
    risk_checks_passed: list[str] = Field(default_factory=list)

    @field_validator("side")
    @classmethod
    def _side_buy_sell(cls, v: str) -> str:
        s = (v or "").strip().lower()
        if s not in ("buy", "sell"):
            raise ValueError("side must be buy or sell")
        return s


class ExecutionIntentTransitionBody(BaseModel):
    action: Literal[
        "submit_for_confirm",
        "confirm",
        "cancel",
        "reject",
        "mark_execution_planned",
        "start_execution",
        "finish_execution",
        "abort_execution",
    ]


def h1_require_trace_on_confirm() -> bool:
    """H-1 可选硬门禁：确认前须至少一条与本 intent 关联的 Harness 留痕。"""
    v = (os.environ.get("SIGNALX_H1_REQUIRE_TRACE_ON_CONFIRM") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def maybe_log_dry_run_submit_after_intent_confirmed(
    st: Storage, row: dict[str, Any]
) -> dict[str, Any]:
    """
    可选运维钩子：INTENT 进入 ``approved``（历史 ``confirmed`` 已迁移）后，用 ``DryRunExecutionAdapter`` 打一条
    **纸面** submit 日志（不调交易所），并写入 ``execution_intents.dry_run_submit_json``。
    默认关闭。
    """
    v = (os.environ.get("SIGNALX_INTENT_LOG_DRY_RUN_SUBMIT") or "").strip().lower()
    if v not in ("1", "true", "yes", "on"):
        return row
    row_st = str(row.get("state") or "").strip().lower()
    if row_st not in ("approved", "confirmed"):
        return row
    iid = int(row.get("id") or 0)
    if iid < 1:
        return row
    from ..execution import DryRunExecutionAdapter, ExchangeSubmitRequest

    ad = DryRunExecutionAdapter()
    req = ExchangeSubmitRequest(
        symbol=str(row.get("symbol") or ""),
        side=str(row.get("side") or ""),
        quantity=str(row.get("quantity") or ""),
    )
    r = ad.submit(req, dry_run=True)
    payload = {
        "order_id": r.order_id,
        "ok": r.ok,
        "message": r.message,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        st.intent_set_dry_run_submit(iid, payload=payload)
    except Exception as exc:
        logger.warning(
            "execution.intent.dry_run_submit persist failed intent_id=%s: %s",
            iid,
            exc,
        )
    refreshed = st.intent_get_by_id(iid)
    out = refreshed if refreshed is not None else row
    logger.info(
        "execution.intent.dry_run_submit intent_id=%s symbol=%s side=%s qty=%s "
        "order_id=%s ok=%s",
        iid,
        req.symbol,
        req.side,
        req.quantity,
        r.order_id,
        r.ok,
    )
    return out


def intent_row_to_api_item(row: dict) -> dict:
    rc: list[str] | object = []
    raw = row.get("risk_checks_json")
    if raw:
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
            rc = data if isinstance(data, list) else []
        except json.JSONDecodeError:
            rc = []
    drs: dict[str, Any] | None = None
    raw_drs = row.get("dry_run_submit_json")
    if raw_drs:
        try:
            data = json.loads(raw_drs) if isinstance(raw_drs, str) else raw_drs
            drs = data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            drs = None
    return {
        "intent_id": row["id"],
        "user_id": row["user_id"],
        "exchange": row["exchange"],
        "symbol": row["symbol"],
        "side": row["side"],
        "quantity": row["quantity"],
        "state": row["state"],
        "risk_checks_passed": rc,
        "error_message": row.get("error_message"),
        "confirmed_at": row.get("confirmed_at"),
        "dry_run_submit": drs,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }
