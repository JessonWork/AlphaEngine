"""T-061：ExecutionAdapter Protocol 结构探针（无实盘）。"""
from __future__ import annotations

from core.execution import (
    DryRunExecutionAdapter,
    ExchangeSubmitRequest,
    ExchangeSubmitResult,
    ExecutionAdapter,
)


class _PaperAdapter:
    def submit(
        self,
        req: ExchangeSubmitRequest,
        *,
        dry_run: bool = False,
    ) -> ExchangeSubmitResult:
        _ = req
        return ExchangeSubmitResult(
            ok=True,
            order_id="paper-1" if dry_run else "live-disabled",
            message="stub",
        )


def test_execution_adapter_protocol():
    ad: ExecutionAdapter = _PaperAdapter()
    r = ad.submit(
        ExchangeSubmitRequest(symbol="BTC-USDT", side="buy", quantity="0.001"),
        dry_run=True,
    )
    assert r.ok and r.order_id


def test_dry_run_execution_adapter_is_protocol_compatible():
    ad: ExecutionAdapter = DryRunExecutionAdapter()
    r = ad.submit(
        ExchangeSubmitRequest(symbol="BTC-USDT", side="buy", quantity="0.001"),
        dry_run=True,
    )
    assert r.ok and r.order_id and r.order_id.startswith("dry-run:")
    r2 = ad.submit(
        ExchangeSubmitRequest(symbol="BTC-USDT", side="buy", quantity="0.001"),
        dry_run=False,
    )
    assert r2.ok and r2.order_id == "live-disabled"
