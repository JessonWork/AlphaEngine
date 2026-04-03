"""
INTENT 状态推进后的执行侧衔接：生成并持久化 ExecutionPlan + RiskVerdict 快照。

在 ``mark_execution_planned`` 成功后将计划写入 ``execution_plans`` 表。
"""
from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from ..decision import assemble_decision_context
from ..decision.intent_from_row import strategy_intent_from_execution_row
from ..domain.serialization import execution_plan_to_plain, risk_verdict_to_plain
from ..execution.planning import build_execution_plan
from ..foundation.config import get_config
from ..risk.gates import evaluate_strategy_intent

if TYPE_CHECKING:
    from ..intelligence.storage import Storage


def sync_execution_plan_after_intent_transition(
    storage: "Storage",
    row: dict[str, Any],
    *,
    action: str,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    若动作为 ``mark_execution_planned`` 且当前行为 ``execution_planned``，写入/覆盖计划行。
    返回落库后的 plan JSON（字典），若跳过则返回 None。
    """
    act = (action or "").strip().lower()
    st = str(row.get("state") or "").strip().lower()
    if act != "mark_execution_planned" or st != "execution_planned":
        return None
    cfg = cfg or get_config()
    spec = strategy_intent_from_execution_row(row)
    ctx = assemble_decision_context(
        opportunity_ref=f"intent:{row.get('id')}",
        cfg=cfg,
        user_profile={"user_id": row.get("user_id")},
    )
    verdict = evaluate_strategy_intent(spec, ctx)
    venue = str(row.get("exchange") or "unknown").strip().lower() or "unknown"
    plan = build_execution_plan(spec, verdict, primary_venue=venue)
    plan_plain: dict[str, Any] = (
        execution_plan_to_plain(plan) if plan is not None else {}
    )
    verdict_plain = risk_verdict_to_plain(verdict)
    iid = int(row.get("id") or 0)
    if iid < 1:
        return None
    storage.execution_plan_upsert_for_intent(
        iid,
        plan_json=json.dumps(plan_plain, ensure_ascii=False),
        risk_verdict_json=json.dumps(verdict_plain, ensure_ascii=False),
    )
    return plan_plain
