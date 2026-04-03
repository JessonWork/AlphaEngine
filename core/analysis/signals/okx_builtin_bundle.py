"""OKX 公开行情 → 内置注册表特征子集（所级引擎与链上管道复用）。"""
from __future__ import annotations

import logging
from typing import Any

from ..features.registry import FeatureDefinition, builtin_definitions_subset
from ..features.return_1bar import compute_return_1bar
from ...intelligence.ingestion.fetchers.okx_market import (
    closes_from_okx_candles,
    okx_fetch_candles_sync,
)
from ...intelligence.ingestion.fetchers.ticker_snapshot import fetch_okx_ticker_sync

logger = logging.getLogger(__name__)


def fetch_okx_builtin_bundle(
    inst_id: str | None,
) -> tuple[tuple[FeatureDefinition, ...], dict[str, Any]]:
    """对给定 ``instId`` 拉 ticker + 日 K；失败或缺参则返回空。"""
    if not (inst_id or "").strip():
        return (), {}
    inst = str(inst_id).strip()
    snap = fetch_okx_ticker_sync(inst_id=inst)
    if snap is None:
        return (), {}
    extra: dict[str, Any] = {
        "raw_exchange_ticker": {
            "inst_id": snap.inst_id,
            "last": snap.last,
            "ts_ms": snap.ts_ms,
            "source": snap.source,
        }
    }
    ids = ["raw.exchange.ticker"]
    try:
        rows = okx_fetch_candles_sync(inst_id=inst, bar="1D", limit=8)
        closes = closes_from_okx_candles(rows)
        rb = compute_return_1bar(closes)
        if rb is not None:
            extra["feat_return_1bar"] = round(float(rb.ratio), 8)
            ids.append("feat.return_1bar")
    except (OSError, RuntimeError, ValueError, TypeError):
        logger.debug("OKX 1D return skipped for %s", inst, exc_info=False)
    return builtin_definitions_subset(*ids), extra
