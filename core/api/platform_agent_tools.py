"""平台 Agent 可调用的只读工具（stub/chat 共用 dispatch）。"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError

from .strategy_backtest_api import (
    BacktestCreateBody,
    _pydantic_validation_detail,
    _run_backtest_create_envelope,
)
from .unified_signals import collect_unified_signals, unified_signal_item_by_public_id
from .v1_envelope import API_SCHEMA_VERSION, v1_item, v1_items
from ..analysis.features.registry import builtin_feature_registry_dict
from ..intelligence.storage import Storage


def _tool_search_signals(st: Storage, args: dict[str, Any]) -> dict:
    args = args if isinstance(args, dict) else {}
    sig_raw = args.get("signal_id")
    if sig_raw is not None and str(sig_raw).strip():
        item = unified_signal_item_by_public_id(st, str(sig_raw))
        if item is None:
            raise HTTPException(status_code=404, detail="Not found")
        return v1_item(item)
    raw_lim = args.get("limit", 50)
    try:
        limit = int(raw_lim)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="limit must be an integer") from None
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be 1..200")
    feed = str(args.get("feed", "all") or "all")
    chain_raw = args.get("chain")
    chain = str(chain_raw).strip() if chain_raw is not None else None
    if chain == "":
        chain = None
    items = collect_unified_signals(st, limit=limit, feed=feed, chain=chain)
    return v1_items(items)


def _tool_list_feature_definitions(_args: dict[str, Any]) -> dict:
    inner = builtin_feature_registry_dict()
    return {"schema_version": API_SCHEMA_VERSION, **inner}


def _tool_submit_backtest(st: Storage, args: dict[str, Any]) -> dict:
    raw_ver = args.get("strategy_version", 1)
    try:
        strategy_version = int(raw_ver)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="strategy_version must be an integer",
        ) from None
    try:
        body = BacktestCreateBody.model_validate(
            {
                "strategy_id": args.get("strategy_id"),
                "strategy_version": strategy_version,
                "feature_manifest_hash": args.get("feature_manifest_hash"),
            }
        )
    except ValidationError as e:
        raise HTTPException(
            status_code=400,
            detail=_pydantic_validation_detail(e),
        ) from e
    return _run_backtest_create_envelope(st, body)


def platform_tool_dispatch(st: Storage, name: str, args: dict[str, Any]) -> tuple[bool, dict]:
    """供平台 Agent Harness 调用；将 HTTPException 转为 (False, {error, ...})。"""
    args = args if isinstance(args, dict) else {}
    try:
        if name == "search_signals":
            return True, _tool_search_signals(st, args)
        if name == "list_feature_definitions":
            return True, _tool_list_feature_definitions(args)
        if name == "submit_backtest":
            return True, _tool_submit_backtest(st, args)
        return False, {"error": "unknown_tool", "name": name}
    except HTTPException as e:
        detail = e.detail
        if not isinstance(detail, str):
            detail = str(detail)
        return False, {"error": detail, "status_code": int(e.status_code)}
