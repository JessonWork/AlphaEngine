import asyncio

import pytest

from core.support.app_background import shutdown_background_tasks, track_background_task


@pytest.mark.asyncio
async def test_shutdown_cancels_tracked_tasks():
    app = type("A", (), {"bot_data": {}})()

    async def slow():
        while True:
            await asyncio.sleep(3600)

    t = asyncio.create_task(slow())
    track_background_task(app, t)
    await asyncio.sleep(0)  # let task reach first await
    await shutdown_background_tasks(app)
    assert t.cancelled()
    assert app.bot_data.get("_alphaengine_background_tasks") is None
