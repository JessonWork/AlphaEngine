"""FastAPI lifespan：Storage 初始化与 API 限流后端。"""
from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api_rate_limit import make_limiter_pair
from ..foundation.config import get_config, log_storage_connection
from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    cfg = get_config()
    log_storage_connection(logger, cfg, prefix="API")
    storage = Storage(cfg["storage_uri"])
    storage.init_db()
    storage.init_signals_db()
    app.state.storage = storage
    raw_rpm = (os.environ.get("SIGNALX_API_RATE_LIMIT_PER_MINUTE", "") or "").strip()
    try:
        rpm = int(raw_rpm) if raw_rpm else 0
    except ValueError:
        rpm = 0
    rpm = max(0, min(10_000, rpm))
    raw_ip = (os.environ.get("SIGNALX_API_RATE_LIMIT_PER_MINUTE_IP", "") or "").strip()
    try:
        rpm_ip = int(raw_ip) if raw_ip else 0
    except ValueError:
        rpm_ip = 0
    rpm_ip = max(0, min(10_000, rpm_ip))
    redis_url = (os.environ.get("SIGNALX_API_REDIS_URL") or "").strip()
    key_prefix = (
        os.environ.get("SIGNALX_API_REDIS_KEY_PREFIX") or "alphaengine:api:rl"
    ).strip()
    lim_k, lim_ip_lim, rcli = make_limiter_pair(
        rpm,
        rpm_ip,
        redis_url=redis_url or None,
        key_prefix=key_prefix or "alphaengine:api:rl",
    )
    app.state.rate_limiter = lim_k
    app.state.rate_limiter_ip = lim_ip_lim
    app.state._api_redis_rl = rcli
    app.state.api_rate_limit_rpm_key = rpm
    app.state.api_rate_limit_rpm_ip = rpm_ip
    if rcli is not None:
        logger.info(
            "API rate limit via Redis (prefix=%s, rpm_key=%s, rpm_ip=%s)",
            key_prefix,
            rpm or "off",
            rpm_ip or "off",
        )
    yield
    if rcli is not None:
        try:
            rcli.close()
        except Exception:
            pass
