"""统一 API 错误 JSON（与成功体 schema_version 对齐）。"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.status import HTTP_422_UNPROCESSABLE_CONTENT

API_SCHEMA_VERSION = 1


def _json_safe_validation_detail(raw: list) -> list[dict[str, Any]]:
    """ctx 内可能含 BaseException，需可 JSON 序列化。"""

    def _fix(o: object) -> object:
        if isinstance(o, BaseException):
            return str(o)
        if isinstance(o, dict):
            return {str(k): _fix(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_fix(x) for x in o]
        return o

    return [_fix(e) if isinstance(e, dict) else e for e in raw]


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ):
        body = {
            "schema_version": API_SCHEMA_VERSION,
            "error": {"code": exc.status_code, "detail": exc.detail},
        }
        headers = dict(exc.headers) if exc.headers else {}
        return JSONResponse(status_code=exc.status_code, content=body, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "schema_version": API_SCHEMA_VERSION,
                "error": {
                    "code": 422,
                    "detail": _json_safe_validation_detail(exc.errors()),
                },
            },
        )
