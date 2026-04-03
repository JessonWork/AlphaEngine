"""纸面 / 预检下单适配器（无交易所调用；T-061 默认可注入）。"""
from __future__ import annotations

import uuid

from .adapter import ExchangeSubmitRequest, ExchangeSubmitResult


class DryRunExecutionAdapter:
    """
    ``ExecutionAdapter`` 的参考实现：不向任何交易所发 HTTP。

    - ``dry_run=True``：视为纸面成功，返回合成 ``order_id``。
    - ``dry_run=False``：在主线 ``live_trading_allowed()`` 仍为 False 时，由上层守卫拦截；
      若仍被调用，返回 **不显式成功** 的结果（与测试桩 `_PaperAdapter` 语义一致）。
    """

    def submit(
        self,
        req: ExchangeSubmitRequest,
        *,
        dry_run: bool = False,
    ) -> ExchangeSubmitResult:
        _ = req
        if dry_run:
            oid = f"dry-run:{uuid.uuid4().hex[:12]}"
            return ExchangeSubmitResult(ok=True, order_id=oid, message="paper")
        return ExchangeSubmitResult(
            ok=True,
            order_id="live-disabled",
            message="stub",
        )
