"""HTTP 中间件（与路由解耦，便于单测与复用）。"""
from __future__ import annotations

from fastapi import FastAPI, Request

from .v1_envelope import API_SCHEMA_VERSION


def register_v1_schema_headers(app: FastAPI) -> None:
    """为 `/v1/*`、`/agent/*` 附加 API 与 JSON 合同版本响应头。"""

    @app.middleware("http")
    async def v1_schema_headers(request: Request, call_next):
        response = await call_next(request)
        p = request.url.path
        if p.startswith("/v1/") or p.startswith("/agent/"):
            response.headers["X-AlphaEngine-Api-Version"] = "1"
            response.headers["X-AlphaEngine-Schema-Version"] = str(API_SCHEMA_VERSION)
        return response
