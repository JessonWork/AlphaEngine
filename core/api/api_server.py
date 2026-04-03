"""HTTP API 应用工厂：挂载路由与中间件。"""
from __future__ import annotations

from fastapi import Depends, FastAPI

from .api_auth import _auth_and_limit
from .api_env import api_docs_enabled
from .api_errors import register_exception_handlers
from .api_lifespan import lifespan
from .api_middleware import register_v1_schema_headers
from .routers.agent_invoke import router as agent_invoke_router
from .routers.execution_intents import router as execution_intents_router
from .routers.harness_verification import router as harness_verification_router
from .routers.health import router as health_router
from .routers.signals_feed import router as signals_feed_router
from .routers.strategies_backtests import router as strategies_backtests_router


def create_app() -> FastAPI:
    fa_kw: dict = {
        "title": "AlphaEngine API",
        "version": "1",
        "lifespan": lifespan,
    }
    if not api_docs_enabled():
        fa_kw["docs_url"] = None
        fa_kw["redoc_url"] = None
        fa_kw["openapi_url"] = None
    app = FastAPI(**fa_kw)
    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(
        harness_verification_router,
        dependencies=[Depends(_auth_and_limit)],
    )
    app.include_router(
        signals_feed_router,
        dependencies=[Depends(_auth_and_limit)],
    )
    app.include_router(
        execution_intents_router,
        dependencies=[Depends(_auth_and_limit)],
    )
    app.include_router(
        strategies_backtests_router,
        dependencies=[Depends(_auth_and_limit)],
    )
    app.include_router(
        agent_invoke_router,
        dependencies=[Depends(_auth_and_limit)],
    )

    register_v1_schema_headers(app)

    return app
