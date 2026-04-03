"""D-01 采集/作业：异步重试与幂等键落库（与具体 SQL 方言无关）。

幂等状态见 `Storage.ingest_*` 与表 `ingest_runs`。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


async def retry_async(
    factory: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 3,
    delays_sec: tuple[float, ...] = (0.5, 1.5, 4.0),
    label: str = "",
) -> T:
    """
    对易抖动的外部 I/O（抓取、Webhook）做有限次重试；各次之间 `asyncio.sleep`。
    与 `ingest_runs` 幂等正交：可组合使用（先幂等放行，再对单步 retry）。
    """
    last_exc: BaseException | None = None
    attempts = max(1, min(20, int(max_attempts)))
    for attempt in range(attempts):
        try:
            return await factory()
        except BaseException as e:
            last_exc = e
            if attempt + 1 >= attempts:
                break
            idx = min(attempt, len(delays_sec) - 1)
            d = max(0.0, float(delays_sec[idx]))
            logger.warning(
                "ingest.retry_async %s attempt %s/%s sleep=%ss: %s",
                label or "job",
                attempt + 1,
                attempts,
                d,
                e,
            )
            await asyncio.sleep(d)
    assert last_exc is not None
    raise last_exc
