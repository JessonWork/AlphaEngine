"""OKX v5 公开市场数据（K 线）：无需 API Key，与私有接口共用 `SIGNALX_OKX_API_BASE`。"""
from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)


def okx_public_base_url() -> str:
    return (
        (os.environ.get("SIGNALX_OKX_API_BASE", "") or "").strip()
        or "https://www.okx.com"
    ).rstrip("/")


def okx_fetch_candles_sync(
    *,
    inst_id: str,
    bar: str = "1D",
    limit: int = 100,
    base_url: str | None = None,
    timeout: float = 30.0,
) -> list[list[str]]:
    """
    GET /api/v5/market/candles

    每行：`ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm`（字符串）。
    """
    inst = (inst_id or "").strip()
    if not inst:
        raise ValueError("inst_id required")
    base = (base_url or okx_public_base_url()).rstrip("/")
    lim = max(5, min(300, int(limit)))
    url = f"{base}/api/v5/market/candles"
    params = {
        "instId": inst,
        "bar": (bar or "1D").strip(),
        "limit": str(lim),
    }
    with httpx.Client(timeout=timeout) as client:
        r = client.get(url, params=params)
        r.raise_for_status()
        payload: dict[str, Any] = r.json()
    if str(payload.get("code", "")) != "0":
        msg = payload.get("msg", "okx error")
        raise RuntimeError(f"OKX market/candles: {msg}")
    data = payload.get("data")
    if not isinstance(data, list) or not data:
        raise RuntimeError("OKX market/candles: empty data")
    return data  # type: ignore[return-value]


def closes_from_okx_candles(rows: list[list[str]]) -> list[float]:
    """按时间升序收票价，用于日（或 bar）收益率。"""
    sorted_rows = sorted(rows, key=lambda r: int(r[0]))
    out: list[float] = []
    for r in sorted_rows:
        if len(r) < 5:
            continue
        out.append(float(r[4]))
    if len(out) < 2:
        raise ValueError("not enough candle closes")
    return out
