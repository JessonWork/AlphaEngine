"""Gate.io HTTP API v4 签名（与官方 gateapi-python gen_sign 对齐）。"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import httpx

__all__ = [
    "gateio_v4_sign_headers",
    "gateio_v4_signed_get",
    "gateio_v4_signed_request",
]


def gateio_v4_sign_headers(
    method: str,
    request_path: str,
    query_string: str,
    payload_body: str | None,
    api_key: str,
    api_secret: str,
    *,
    now: float | None = None,
) -> dict[str, str]:
    """
    :param request_path: 须与 HTTP 路径一致，例如 ``/api/v4/spot/accounts``
    :param query_string: URL 查询串（不含 ``?``），无则 ``""``；须与实际请求一致
    :param payload_body: POST/PUT 时原始 body 字符串；GET 一般为 ``None``（等价于空体 SHA512）
    """
    t = time.time() if now is None else float(now)
    m = hashlib.sha512()
    if payload_body is not None:
        m.update(payload_body.encode("utf-8"))
    hashed_payload = m.hexdigest()
    s = "%s\n%s\n%s\n%s\n%s" % (
        method.upper(),
        request_path,
        query_string or "",
        hashed_payload,
        t,
    )
    sign = hmac.new(
        api_secret.encode("utf-8"),
        s.encode("utf-8"),
        hashlib.sha512,
    ).hexdigest()
    return {
        "KEY": api_key,
        "Timestamp": str(t),
        "SIGN": sign,
        "Accept": "application/json",
    }


def _full_path_v4(path_under_v4: str) -> str:
    p = (path_under_v4 or "").strip()
    if p.startswith("/"):
        p = p[1:]
    return f"/api/v4/{p}"


async def gateio_v4_signed_request(
    client: httpx.AsyncClient,
    base_url: str,
    method: str,
    path_under_v4: str,
    api_key: str,
    api_secret: str,
    *,
    query: dict[str, Any] | None = None,
    json_body: Any | None = None,
) -> httpx.Response:
    """
    :param base_url: 如 ``https://api.gateio.ws``；模拟盘/测试网时换 Gate 文档中的根 URL
    :param path_under_v4: 如 ``spot/accounts``（勿含 ``/api/v4`` 前缀）
    """
    base = (base_url or "").strip().rstrip("/")
    if not base:
        raise ValueError("base_url required")
    rel = _full_path_v4(path_under_v4)
    query_string = ""
    if query:
        query_string = urlencode(sorted((str(k), str(v)) for k, v in query.items()))
    payload_str: str | None = None
    if json_body is not None:
        import json

        payload_str = json.dumps(json_body)
    headers = gateio_v4_sign_headers(
        method,
        rel,
        query_string,
        payload_str,
        api_key,
        api_secret,
    )
    url = f"{base}{rel}"
    if query_string:
        url = f"{url}?{query_string}"
    method_u = method.upper()
    if method_u == "GET":
        return await client.get(url, headers=headers)
    if method_u == "POST":
        headers = {**headers, "Content-Type": "application/json"}
        return await client.post(url, headers=headers, content=payload_str or "{}")
    raise ValueError(f"unsupported method {method}")


async def gateio_v4_signed_get(
    client: httpx.AsyncClient,
    base_url: str,
    path_under_v4: str,
    api_key: str,
    api_secret: str,
    *,
    query: dict[str, Any] | None = None,
) -> httpx.Response:
    return await gateio_v4_signed_request(
        client,
        base_url,
        "GET",
        path_under_v4,
        api_key,
        api_secret,
        query=query,
    )
