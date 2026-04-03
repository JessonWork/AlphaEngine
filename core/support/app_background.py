"""注册并在 Application 关机时取消 asyncio 后台任务（避免 Ctrl+C 后 httpx 清理报错）。"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)

_TASKS_KEY = "_alphaengine_background_tasks"


def track_background_task(application: Any, task: asyncio.Task) -> None:
    application.bot_data.setdefault(_TASKS_KEY, []).append(task)


async def shutdown_background_tasks(application: Any) -> None:
    tasks = list((application.bot_data or {}).pop(_TASKS_KEY, None) or [])
    for t in tasks:
        if not t.done():
            t.cancel()
    if tasks:
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, Exception) and not isinstance(
                r, (asyncio.CancelledError,)
            ):
                logger.debug("Background task ended with: %s", r)
