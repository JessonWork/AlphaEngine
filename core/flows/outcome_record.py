"""Post-trade 占位：在 INTENT 执行终局写入可审计快照（execution_intent_outcomes）。"""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)


def record_execution_outcome_after_terminal(
    storage: "Storage",
    row: dict[str, Any],
    *,
    action: str,
) -> None:
    """
    在 ``finish_execution`` / ``abort_execution`` 成功落库且子单腿状态已更新后调用，
    聚合腿状态与 INTENT 摘要供报表 / 归因扩展。
    """
    act = (action or "").strip().lower()
    st = str(row.get("state") or "").strip().lower()
    if act not in ("finish_execution", "abort_execution"):
        return
    if st not in ("finished", "canceled"):
        return
    iid = int(row.get("id") or 0)
    if iid < 1:
        return

    legs = storage.oms_legs_list_for_intent(iid)
    counts = Counter((l.get("state") or "").strip().lower() for l in legs)
    total = len(legs)
    filled_n = int(counts.get("filled", 0))
    fill_ratio: float | None = (filled_n / total) if total else None

    plan_row = storage.execution_plan_get_for_intent(iid)
    plan_id: str | None = None
    if plan_row and isinstance(plan_row.get("plan"), dict):
        raw = plan_row["plan"].get("execution_plan_id")
        plan_id = str(raw) if raw is not None else None

    now_iso = datetime.now(timezone.utc).isoformat()
    legs_snapshot = [
        {
            "leg_index": l.get("leg_index"),
            "state": l.get("state"),
            "venue": l.get("venue"),
            "external_order_id": l.get("external_order_id"),
        }
        for l in legs
    ]

    payload: dict[str, Any] = {
        "schema": "execution_outcome_v1",
        "intent_id": iid,
        "terminal_action": act,
        "intent_state": st,
        "recorded_at_utc": now_iso,
        "intent_snapshot": {
            "user_id": row.get("user_id"),
            "exchange": row.get("exchange"),
            "symbol": row.get("symbol"),
            "side": row.get("side"),
            "quantity": row.get("quantity"),
        },
        "execution_plan_id": plan_id,
        "leg_state_counts": dict(counts),
        "legs_snapshot": legs_snapshot,
        "post_trade_stub": {
            "fill_ratio": fill_ratio,
            "leg_count": total,
            "note": "synthetic until venue reconciliation / fills API",
        },
    }

    storage.execution_outcome_upsert(
        iid,
        outcome_json=json.dumps(payload, ensure_ascii=False),
    )
    logger.info("execution.outcome.recorded intent_id=%s action=%s", iid, act)
