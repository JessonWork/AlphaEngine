"""runtime.ingest.retry_async。"""
from __future__ import annotations

import pytest

from core.intelligence.ingestion.ingest import retry_async


@pytest.mark.asyncio
async def test_retry_async_succeeds_second_attempt():
    n = {"c": 0}

    async def flaky():
        n["c"] += 1
        if n["c"] < 2:
            raise RuntimeError("transient")
        return 42

    v = await retry_async(flaky, max_attempts=3, delays_sec=(0.01, 0.02), label="t")
    assert v == 42
    assert n["c"] == 2


@pytest.mark.asyncio
async def test_retry_async_raises_after_exhausted():
    async def always_fail():
        raise ValueError("x")

    with pytest.raises(ValueError, match="x"):
        await retry_async(
            always_fail, max_attempts=2, delays_sec=(0.01,), label="f"
        )
