"""API Key 校验与 per-key / per-IP 限流依赖。"""
from __future__ import annotations

import os
from typing import Annotated

from fastapi import Header, HTTPException, Request


def _trust_forwarded_headers() -> bool:
    v = (os.environ.get("SIGNALX_API_TRUST_PROXY") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _client_ip(request: Request) -> str:
    if _trust_forwarded_headers():
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            part = fwd.split(",")[0].strip()
            if part:
                return part[:128]
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            part = real_ip.split(",")[0].strip()
            if part:
                return part[:128]
    if request.client and request.client.host:
        return str(request.client.host)[:128]
    return "unknown"


def _configured_api_keys() -> frozenset[str]:
    keys: list[str] = []
    a = (os.environ.get("SIGNALX_API_KEY") or "").strip()
    if a:
        keys.append(a)
    b = (os.environ.get("SIGNALX_API_KEYS") or "").strip()
    if b:
        keys.extend(x.strip() for x in b.split(",") if x.strip())
    return frozenset(keys)


def _client_token_from_headers(
    authorization: str | None,
    x_api_key: str | None,
) -> str | None:
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if x_api_key is not None and str(x_api_key).strip():
        token = str(x_api_key).strip()
    return token


def _auth_and_limit(
    request: Request,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> None:
    expected = _configured_api_keys()
    if not expected:
        raise HTTPException(status_code=503, detail="SIGNALX_API_KEY not configured")
    token = _client_token_from_headers(authorization, x_api_key)
    if not token or token not in expected:
        raise HTTPException(status_code=401, detail="Unauthorized")
    lim = getattr(request.app.state, "rate_limiter", None)
    if lim is not None and not lim.allow(token):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": "60"},
        )
    lim_ip = getattr(request.app.state, "rate_limiter_ip", None)
    if lim_ip is not None:
        ip_key = f"ip:{_client_ip(request)}"
        if not lim_ip.allow(ip_key):
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded (client)",
                headers={"Retry-After": "60"},
            )
