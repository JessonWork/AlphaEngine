"""链上打分管道：可选 OKX 特征（与所级 ``SIGNALX_ENGINE_OKX_*`` 独立开关）。"""
from __future__ import annotations

import os
from typing import Any

from ..features.registry import FeatureDefinition
from ...intelligence.ingestion.fetchers.ticker_snapshot import okx_inst_id_from_chain_symbol
from .okx_builtin_bundle import fetch_okx_builtin_bundle


def _chain_okx_features_enabled() -> bool:
    v = (os.environ.get("SIGNALX_CHAIN_OKX_FEATURES") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def chain_okx_feature_bundle(
    symbol: str | None,
) -> tuple[tuple[FeatureDefinition, ...], dict[str, Any]]:
    if not _chain_okx_features_enabled():
        return (), {}
    inst = okx_inst_id_from_chain_symbol(symbol)
    return fetch_okx_builtin_bundle(inst)
