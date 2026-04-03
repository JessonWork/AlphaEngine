"""回测：OKX K 线 + 策略 entry/exit DSL 逐步模拟；失败则合成收益（CI/离线）。"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import statistics
from typing import Any

from core.analysis.features.registry import builtin_feature_registry_dict
from core.intelligence.storage import Storage
from core.intelligence.ingestion.fetchers.okx_market import (
    closes_from_okx_candles,
    okx_fetch_candles_sync,
    okx_public_base_url,
)
from core.analysis.backtest.strategy_sim import (
    period_returns_from_equity,
    simulate_long_only_on_closes,
)

logger = logging.getLogger(__name__)


def _feature_manifest_alignment(feature_manifest_hash: str) -> dict[str, Any]:
    """盒 2：将本次运行的 manifest 与内置注册表对比，写入 metrics（可观测、不门禁）。"""
    reg = builtin_feature_registry_dict()
    builtin_h = reg["feature_manifest_hash"]
    got = (feature_manifest_hash or "").strip()
    return {
        "feature_manifest_builtin_hash": builtin_h,
        "feature_manifest_matches_builtin": got == builtin_h,
        "feature_manifest_builtin_count": int(reg["count"]),
    }


def _max_drawdown(equity: list[float]) -> float:
    if not equity:
        return 0.0
    peak = equity[0]
    max_dd = 0.0
    for x in equity:
        peak = max(peak, x)
        if peak > 0:
            max_dd = max(max_dd, (peak - x) / peak)
    return max_dd


def _summary_from_returns(
    rets: list[float],
    *,
    kernel: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not rets:
        raise ValueError("no returns")
    equity = [1.0]
    for r in rets:
        equity.append(equity[-1] * (1 + r))
    roi = equity[-1] / equity[0] - 1.0
    max_dd = _max_drawdown(equity)
    mr = sum(rets) / len(rets)
    s = statistics.pstdev(rets) if len(rets) > 1 else 0.0
    sharpe = (mr / s) * (252**0.5) if s > 1e-12 else 0.0
    wins = sum(1 for r in rets if r > 0)
    win_rate = wins / len(rets)
    out: dict[str, Any] = {
        "roi": round(float(roi), 6),
        "sharpe": round(float(sharpe), 6),
        "max_drawdown": round(float(max_dd), 6),
        "win_rate": round(float(win_rate), 6),
        "n_periods": len(rets),
        "kernel": kernel,
    }
    if extra:
        out.update(extra)
    return out


def synthetic_backtest_metrics(
    *,
    strategy_id: str,
    strategy_version: int,
    feature_manifest_hash: str,
    n_periods: int = 64,
) -> dict[str, Any]:
    """确定性合成周期收益（无网络；**不**跑 K 线 DSL）。"""
    raw = f"{feature_manifest_hash}:{strategy_id}:{strategy_version}"
    seed = int(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16], 16)
    rng = random.Random(seed)
    n = max(10, min(512, int(n_periods)))
    rets: list[float] = []
    for _ in range(n):
        rets.append(rng.gauss(0.0008, 0.02))
    out = _summary_from_returns(rets, kernel="placeholder_synthetic_v1")
    out.update(_feature_manifest_alignment(feature_manifest_hash))
    return out


def _fetch_okx_closes() -> tuple[list[float], dict[str, Any]]:
    inst = (os.environ.get("SIGNALX_BACKTEST_OKX_INST_ID") or "BTC-USDT").strip()
    bar = (os.environ.get("SIGNALX_BACKTEST_OKX_BAR") or "1D").strip()
    raw_lim = (os.environ.get("SIGNALX_BACKTEST_OKX_LIMIT") or "100").strip()
    limit = int(raw_lim) if raw_lim else 100
    base = (os.environ.get("SIGNALX_OKX_API_BASE") or "").strip() or None
    rows = okx_fetch_candles_sync(
        inst_id=inst,
        bar=bar,
        limit=limit,
        base_url=base,
    )
    closes = closes_from_okx_candles(rows)
    extra = {
        "inst_id": inst,
        "bar": bar,
        "api_base": okx_public_base_url(),
    }
    return closes, extra


def _run_metrics_for_backtest(strat: dict, strategy_id: str, ver: int, fh: str) -> dict[str, Any]:
    entry = json.loads(strat["entry_expr"])
    exit_ = json.loads(strat["exit_expr"])
    if _backtest_use_okx():
        try:
            closes, mextra = _fetch_okx_closes()
            equity, transitions = simulate_long_only_on_closes(
                closes, entry, exit_
            )
            rets = period_returns_from_equity(equity)
            if not rets:
                rets = [0.0]
            extra = {
                **mextra,
                "strategy_id": strategy_id,
                "strategy_version": ver,
                "feature_manifest_hash_prefix": fh[:24],
                "position_transitions": transitions,
                "equity_curve_len": len(equity),
                **_feature_manifest_alignment(fh),
            }
            return _summary_from_returns(
                rets, kernel="okx_strategy_v1", extra=extra
            )
        except Exception as e:
            logger.warning(
                "backtest: OKX + strategy sim failed, using synthetic: %s",
                e,
            )
    return synthetic_backtest_metrics(
        strategy_id=strategy_id,
        strategy_version=ver,
        feature_manifest_hash=fh,
    )


def _backtest_use_okx() -> bool:
    v = (os.environ.get("SIGNALX_BACKTEST_USE_OKX", "1") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


def run_backtest_placeholder(storage: Storage, run_id: int) -> None:
    """执行回测（OKX + 策略 DSL），写回 `backtest_runs`。"""
    row = storage.backtest_get_by_id(run_id)
    if row is None:
        return
    sid = row["strategy_id"]
    ver = int(row["strategy_version"])
    fh = row["feature_manifest_hash"]
    strat = storage.strategy_get(strategy_id=sid, version=ver)
    if strat is None:
        storage.backtest_finish(
            run_id,
            status="failed",
            metrics=None,
            error="strategy not found",
        )
        return
    try:
        storage.backtest_set_running(run_id)
        m = _run_metrics_for_backtest(strat, sid, ver, fh)
        storage.backtest_finish(
            run_id,
            status="succeeded",
            metrics=m,
            error=None,
        )
    except Exception as e:
        storage.backtest_finish(
            run_id,
            status="failed",
            metrics=None,
            error=str(e)[:500],
        )


def backtest_row_to_api_item(row: dict) -> dict:
    """API `item` 形态：解析 metrics_json。"""
    out = {
        "id": row["id"],
        "strategy_id": row["strategy_id"],
        "strategy_version": row["strategy_version"],
        "feature_manifest_hash": row["feature_manifest_hash"],
        "status": row["status"],
        "created_at": row.get("created_at"),
        "finished_at": row.get("finished_at"),
    }
    raw_m = row.get("metrics_json")
    if raw_m:
        try:
            out["metrics"] = (
                json.loads(raw_m) if isinstance(raw_m, str) else raw_m
            )
        except json.JSONDecodeError:
            out["metrics"] = None
    else:
        out["metrics"] = None
    if row.get("error_message"):
        out["error"] = row["error_message"]
    return out
