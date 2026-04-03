"""Execution 层抽象（US-4）：合规闸门 T-060 前禁止实盘实现。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class ExchangeSubmitRequest:
    symbol: str
    side: str
    quantity: str


@dataclass(frozen=True)
class ExchangeSubmitResult:
    ok: bool
    order_id: str | None
    message: str | None = None


@runtime_checkable
class ExecutionAdapter(Protocol):
    """交易所/券商下单统一接口；`dry_run` 为纸交易或预检。"""

    def submit(
        self,
        req: ExchangeSubmitRequest,
        *,
        dry_run: bool = False,
    ) -> ExchangeSubmitResult:
        """返回成交或模拟结果；实盘须通过合规与风控闸门。"""
        ...
