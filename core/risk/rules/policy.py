"""Execution 模式与合规闸门（T-060 前禁止实盘报单）。"""
from __future__ import annotations

import os


def execution_mode() -> str:
    """
    配置意向：`off` | `paper` | `live`。
    - `paper`：仅允许适配器的 `dry_run` / 纸面逻辑（若有）。
    - `live`：**不代表已放行实盘**；须同时满足 `live_trading_allowed()`。
    """
    raw = (os.environ.get("SIGNALX_EXECUTION_MODE") or "off").strip().lower()
    if raw in ("paper", "paper_trade", "dry"):
        return "paper"
    if raw in ("live", "1", "true", "on", "yes"):
        return "live"
    return "off"


def live_trading_allowed() -> bool:
    """
    是否允许向交易所发出 **非模拟** 报单。

    **当前**：恒为 ``False`` — INTENT 状态机与 PRD §12 流程（T-060）未在主线启用。
    合规完成后在此接入显式登记（例如合规工单 ID + 配置密封），**禁止**仅靠裸环境变量默认真报单。
    """
    if execution_mode() != "live":
        return False
    return False
