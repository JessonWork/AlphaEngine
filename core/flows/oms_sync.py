"""OMS 占位：按持久化执行计划在 start_execution 后生成子单腿快照。"""
from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any

from ..execution.connectors.adapter import ExchangeSubmitRequest
from ..execution.connectors.dry_run_adapter import DryRunExecutionAdapter

if TYPE_CHECKING:
    from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)

# finish_execution：收口仍为「开放」的腿（不含 rejected，避免误标 filled）
_FINISHABLE_LEG_STATES = frozenset(
    {
        "created",
        "submitted",
        "acknowledged",
        "partially_filled",
    }
)
_ABORTABLE_LEG_STATES = _FINISHABLE_LEG_STATES | frozenset({"rejected"})


def _oms_dry_run_submit_enabled() -> bool:
    v = (os.environ.get("SIGNALX_OMS_LOG_DRY_RUN_SUBMIT") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def dry_run_submit_order_legs_if_enabled(
    storage: "Storage", row: dict[str, Any]
) -> None:
    """
    start_execution 落腿后可选：对每条 ``created`` 腿调用 ``DryRunExecutionAdapter``（纸面），
    写回 ``external_order_id`` 与 meta。环境变量 ``SIGNALX_OMS_LOG_DRY_RUN_SUBMIT`` 开启时生效。
    """
    if not _oms_dry_run_submit_enabled():
        return
    if str(row.get("state") or "").strip().lower() != "executing":
        return
    iid = int(row.get("id") or 0)
    if iid < 1:
        return
    legs = storage.oms_legs_list_for_intent(iid)
    if not legs:
        return
    symbol = str(row.get("symbol") or "").strip()
    side = str(row.get("side") or "buy").strip().lower()
    if side not in ("buy", "sell"):
        side = "buy"
    qty_raw = str(row.get("quantity") or "0").strip()
    try:
        total_f = abs(float(qty_raw))
    except ValueError:
        total_f = 0.0
    n = max(1, len(legs))
    slice_qty = total_f / n
    qty_str = f"{slice_qty:.12f}".rstrip("0").rstrip(".") or "0"

    adapter = DryRunExecutionAdapter()
    touched = 0
    for leg in legs:
        if str(leg.get("state") or "").strip().lower() != "created":
            continue
        li = int(leg.get("leg_index") or 0)
        if li < 1:
            continue
        req = ExchangeSubmitRequest(symbol=symbol, side=side, quantity=qty_str)
        result = adapter.submit(req, dry_run=True)
        st = "submitted" if result.ok else "rejected"
        patch = {
            "dry_run_adapter": True,
            "submit_ok": result.ok,
            "submit_message": result.message,
            "quantity_sent": qty_str,
            "plan_leg_size": leg.get("size"),
        }
        storage.oms_leg_patch_after_submit(
            iid,
            li,
            external_order_id=result.order_id if result.ok else None,
            state=st,
            meta_patch=patch,
        )
        touched += 1
    if touched:
        logger.info(
            "oms.legs.dry_run_submit intent_id=%s legs_submitted=%s",
            iid,
            touched,
        )


def sync_order_legs_on_terminal_transition(
    storage: "Storage",
    row: dict[str, Any],
    *,
    action: str,
) -> None:
    """INTENT 进入终态时收口子单腿：finished → filled；abort → canceled。"""
    act = (action or "").strip().lower()
    st = str(row.get("state") or "").strip().lower()
    iid = int(row.get("id") or 0)
    if iid < 1:
        return
    terminal = False
    if act == "finish_execution" and st == "finished":
        n = storage.oms_legs_bulk_set_state(
            iid, "filled", from_states=_FINISHABLE_LEG_STATES
        )
        logger.info(
            "oms.legs.terminal intent_id=%s finished legs_updated=%s", iid, n
        )
        terminal = True
    elif act == "abort_execution" and st == "canceled":
        n = storage.oms_legs_bulk_set_state(
            iid, "canceled", from_states=_ABORTABLE_LEG_STATES
        )
        logger.info(
            "oms.legs.terminal intent_id=%s aborted legs_updated=%s", iid, n
        )
        terminal = True
    if not terminal:
        return
    try:
        from .outcome_record import record_execution_outcome_after_terminal

        record_execution_outcome_after_terminal(storage, row, action=act)
    except Exception as exc:
        logger.warning(
            "execution.outcome.record failed intent_id=%s: %s",
            iid,
            exc,
            exc_info=True,
        )


def sync_order_legs_after_start_execution(
    storage: "Storage",
    row: dict[str, Any],
    *,
    action: str,
) -> None:
    if (action or "").strip().lower() != "start_execution":
        return
    if str(row.get("state") or "").strip().lower() != "executing":
        return
    iid = int(row.get("id") or 0)
    if iid < 1:
        return
    pr = storage.execution_plan_get_for_intent(iid)
    if not pr:
        logger.warning(
            "start_execution: no persisted execution plan for intent_id=%s", iid
        )
        return
    plan = pr.get("plan") or {}
    child_orders = plan.get("child_orders") or []
    routes = plan.get("routes") or []
    venue = ""
    if routes and isinstance(routes[0], dict):
        venue = str(routes[0].get("venue") or "").strip()
    if not venue:
        venue = str(row.get("exchange") or "").strip().lower()
    if not child_orders:
        logger.info(
            "start_execution: empty child_orders in plan intent_id=%s", iid
        )
        storage.oms_legs_replace_for_intent(iid, [], venue=venue)
        return
    storage.oms_legs_replace_for_intent(
        iid, child_orders, venue=venue or "unknown"
    )
    dry_run_submit_order_legs_if_enabled(storage, row)
