"""投递与执行链「风控 outlook」：集中 PRD 口径下的门控快照（非替代码内逐条校验）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ...foundation.subscriber_prefs import chain_tier_instant_allowed
from ..rules.policy import execution_mode, live_trading_allowed

if TYPE_CHECKING:
    from ...analysis.signals.scoring import SignalTier


@dataclass(frozen=True)
class ExecutionPathOutlook:
    """
    执行阶段（PRD M-EXE / T-060）：采集管道 **不得** 自动落单；
    半自动 INTENT 仅经 HTTP API，且 ``live_trading_allowed()`` 默认为 False。
    """

    auto_submit_from_pipeline: bool
    live_orders_allowed: bool
    mode: str
    intent_api_path: str = "/v1/execution/intents"


@dataclass(frozen=True)
class ExchangeDeliveryRiskOutlook:
    """交所即时投递：全局档位与模式门槛（静默窗、用户 cap 在投递循环内处理）。"""

    instant_mode_enabled: bool
    tier_eligible_for_instant: bool


@dataclass(frozen=True)
class ChainDeliveryRiskOutlook:
    """链上即时投递：档位、订阅侧是否有任一人需要即时链上档。"""

    instant_mode_enabled: bool
    tier_eligible_for_instant: bool
    any_subscriber_wants_instant: bool


def build_execution_path_outlook() -> ExecutionPathOutlook:
    return ExecutionPathOutlook(
        auto_submit_from_pipeline=False,
        live_orders_allowed=live_trading_allowed(),
        mode=execution_mode(),
    )


def build_exchange_delivery_risk_outlook(
    cfg: dict, ex_tier: str, *, instant: bool
) -> ExchangeDeliveryRiskOutlook:
    allowed = cfg.get("instant_exchange_tiers") or frozenset({"S", "A"})
    t = str(ex_tier).strip().upper()[:1]
    return ExchangeDeliveryRiskOutlook(
        instant_mode_enabled=instant,
        tier_eligible_for_instant=t in allowed,
    )


def build_chain_delivery_risk_outlook(
    cfg: dict,
    tier: "SignalTier",
    *,
    instant_chain: bool,
    chain_subs: list,
) -> ChainDeliveryRiskOutlook:
    allowed = cfg.get("instant_chain_tiers") or frozenset({"S", "A"})
    tv = tier.value.strip().upper()
    tier_ok = tv in allowed
    want_any = any(
        chain_tier_instant_allowed(
            sub.get("plan") or "free",
            tier,
            sub.get("settings") or {},
        )
        for sub in chain_subs
    )
    return ChainDeliveryRiskOutlook(
        instant_mode_enabled=instant_chain,
        tier_eligible_for_instant=tier_ok,
        any_subscriber_wants_instant=want_any,
    )
