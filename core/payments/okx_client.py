"""Minimal OKX v5 REST client: private GET with HMAC-SHA256 + Base64 signature."""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from datetime import datetime, timezone
from typing import Any

import httpx


def okx_iso_timestamp() -> str:
    """OK-ACCESS-TIMESTAMP: ISO8601 with milliseconds, UTC Z suffix."""
    ms = int(time.time() * 1000)
    sec, mpart = divmod(ms, 1000)
    dt = datetime.fromtimestamp(sec, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S") + f".{mpart:03d}Z"


def okx_sign(secret_key: str, prehash: str) -> str:
    mac = hmac.new(
        secret_key.encode("utf-8"),
        prehash.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(mac).decode("utf-8")


def _build_query_string(params: dict[str, Any]) -> str:
    """Sorted query string for request path + signing (OKX v5)."""
    parts: list[str] = []
    for k in sorted(params.keys()):
        v = params[k]
        if v is None:
            continue
        s = str(v).strip()
        if s == "":
            continue
        parts.append(f"{k}={s}")
    return "&".join(parts)


async def okx_private_get(
    client: httpx.AsyncClient,
    *,
    base_url: str,
    api_key: str,
    secret_key: str,
    passphrase: str,
    path: str,
    params: dict[str, Any] | None = None,
    simulated: bool = False,
) -> dict[str, Any]:
    """
    Perform authenticated GET to OKX v5 (e.g. path=/api/v5/asset/deposit-history).
    """
    params = dict(params or {})
    qs = _build_query_string(params)
    request_path = f"{path}?{qs}" if qs else path
    timestamp = okx_iso_timestamp()
    body = ""
    prehash = timestamp + "GET" + request_path + body
    sign = okx_sign(secret_key, prehash)
    headers = {
        "OK-ACCESS-KEY": api_key,
        "OK-ACCESS-SIGN": sign,
        "OK-ACCESS-TIMESTAMP": timestamp,
        "OK-ACCESS-PASSPHRASE": passphrase,
        "Content-Type": "application/json",
    }
    if simulated:
        headers["x-simulated-trading"] = "1"
    url = base_url.rstrip("/") + request_path
    r = await client.get(url, headers=headers, timeout=45.0)
    r.raise_for_status()
    return r.json()
