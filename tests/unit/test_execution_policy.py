"""Execution 策略：T-060 前实盘恒关。"""
from __future__ import annotations

import pytest

from core.execution import execution_mode, live_trading_allowed


def test_live_trading_never_allowed_yet(monkeypatch):
    monkeypatch.delenv("SIGNALX_EXECUTION_MODE", raising=False)
    assert live_trading_allowed() is False
    monkeypatch.setenv("SIGNALX_EXECUTION_MODE", "live")
    assert live_trading_allowed() is False


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("", "off"),
        ("off", "off"),
        ("paper", "paper"),
        ("dry", "paper"),
        ("live", "live"),
        ("1", "live"),
    ],
)
def test_execution_mode_parsing(monkeypatch, raw, expected):
    if raw:
        monkeypatch.setenv("SIGNALX_EXECUTION_MODE", raw)
    else:
        monkeypatch.delenv("SIGNALX_EXECUTION_MODE", raising=False)
    assert execution_mode() == expected
