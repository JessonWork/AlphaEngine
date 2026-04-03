"""verify-us1.sh：可选标志与 G-04 串联（契约回归，不启动真实 TS）。"""
from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_verify_us1_documents_prom_export_switch():
    text = (_REPO_ROOT / "scripts" / "verify-us1.sh").read_text(encoding="utf-8")
    assert "VERIFY_US1_RUN_PROM_EXPORT" in text
    assert "scripts.health_export_prom_metrics" in text
    assert "--stdin" in text


def test_verify_us1_documents_strategy_backtest_list_switch():
    text = (_REPO_ROOT / "scripts" / "verify-us1.sh").read_text(encoding="utf-8")
    assert "VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST" in text
    assert "/v1/strategies" in text
    assert "/v1/backtests" in text


def test_verify_us1_documents_execution_intents_list_switch():
    text = (_REPO_ROOT / "scripts" / "verify-us1.sh").read_text(encoding="utf-8")
    assert "VERIFY_US1_RUN_EXECUTION_INTENTS_LIST" in text
    assert "/v1/execution/intents" in text


def test_verify_us1_documents_health_check_all_switch():
    text = (_REPO_ROOT / "scripts" / "verify-us1.sh").read_text(encoding="utf-8")
    assert "VERIFY_US1_RUN_HEALTH_CHECK_ALL" in text
    assert "health-check.sh" in text
