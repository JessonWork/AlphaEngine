"""OKX 公开 ticker：与注册表 ``raw.exchange.ticker`` 对齐（无密钥）。"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from .okx_market import okx_public_base_url
from ...normalization.models import EventType, ExchangeAnnouncement

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RawTickerSnapshot:
    """最后成交价快照（OKX v5 ``/market/ticker``）。"""

    inst_id: str
    last: str
    ts_ms: str
    source: str = "okx_public_v5"


def okx_inst_id_from_chain_symbol(symbol: str | None) -> str | None:
    """链上池子 ``symbol``（如 PEPE）→ OKX 现货 ``TOKEN-USDT`` 启发式。"""
    tok = (symbol or "").strip().upper()
    if not tok or not tok.replace("_", "").isalnum():
        return None
    return f"{tok}-USDT"


def okx_inst_id_heuristic(ann: ExchangeAnnouncement) -> str | None:
    """从公告推断 OKX ``instId``（启发式；失败则返回 None）。"""
    sym = (ann.symbol or "").strip().upper().replace("/", "-")
    if sym and "-" in sym:
        return sym
    tok = (ann.token or "").strip().upper()
    if not tok or not tok.replace("_", "").isalnum():
        return None
    if ann.event_type == EventType.FUTURES_LISTING:
        return f"{tok}-USDT-SWAP"
    return f"{tok}-USDT"


def fetch_okx_ticker_sync(
    *,
    inst_id: str,
    base_url: str | None = None,
    timeout: float = 10.0,
) -> RawTickerSnapshot | None:
    inst = (inst_id or "").strip()
    if not inst:
        return None
    base = (base_url or okx_public_base_url()).rstrip("/")
    url = f"{base}/api/v5/market/ticker"
    params = {"instId": inst}
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(url, params=params)
            r.raise_for_status()
            payload: dict[str, Any] = r.json()
    except (OSError, httpx.HTTPError, ValueError) as e:
        logger.debug("OKX ticker fetch failed %s: %s", inst, e)
        return None
    if str(payload.get("code", "")) != "0":
        return None
    data = payload.get("data")
    if not isinstance(data, list) or not data:
        return None
    row = data[0]
    if not isinstance(row, dict):
        return None
    last = str(row.get("last") or "").strip()
    ts = str(row.get("ts") or row.get("instId") or "").strip()
    if not last:
        return None
    return RawTickerSnapshot(inst_id=inst, last=last, ts_ms=ts or "0")
