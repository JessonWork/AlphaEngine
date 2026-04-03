"""G-04 / M1：TS 合并 /health → Prometheus textfile 行。"""
from __future__ import annotations

import json
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts import health_export_prom_metrics as prom
from scripts.health_export_prom_metrics import health_merged_body_to_prom_lines

_REPO_ROOT = Path(__file__).resolve().parents[2]

_EXPECTED_GAUGE_NAMES = frozenset(
    {
        "alphaengine_health_ts_gateway_ok",
        "alphaengine_health_ts_stack_ok",
        "alphaengine_health_python_reachable",
        "alphaengine_health_python_db_ok",
        "alphaengine_health_python_upstream_ok",
        "alphaengine_health_python_merge_error",
    }
)


def _metric_names_from_prom_text(text: str) -> set[str]:
    names: set[str] = set()
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[0][0].isalpha():
            names.add(parts[0])
    return names


def test_health_merged_body_emits_stable_metric_set():
    body = {
        "ok": True,
        "gateway_ok": True,
        "python_reachable": True,
        "python_health": {"ok": True, "db_ok": True},
    }
    text = "\n".join(health_merged_body_to_prom_lines(body))
    assert _metric_names_from_prom_text(text) == _EXPECTED_GAUGE_NAMES


def test_main_stdin_success(capsys):
    body = {
        "ok": True,
        "gateway_ok": True,
        "python_reachable": True,
        "python_health": {"ok": True, "db_ok": True},
    }
    inp = StringIO(json.dumps(body))
    with patch.object(prom.sys, "stdin", inp):
        assert prom.main(["--stdin"]) == 0
    out = capsys.readouterr().out
    assert "alphaengine_health_ts_stack_ok 1" in out
    assert _metric_names_from_prom_text(out) == _EXPECTED_GAUGE_NAMES


def test_main_stdin_not_object_returns_1(capsys):
    inp = StringIO("[1, 2, 3]")
    with patch.object(prom.sys, "stdin", inp):
        assert prom.main(["--stdin"]) == 1
    assert "health_export_prom_metrics:" in capsys.readouterr().err


def test_main_stdin_invalid_json_returns_1(capsys):
    inp = StringIO("not json")
    with patch.object(prom.sys, "stdin", inp):
        assert prom.main(["--stdin"]) == 1


def test_main_url_success_uses_urlopen(capsys):
    body = {
        "ok": True,
        "gateway_ok": True,
        "python_reachable": True,
        "python_health": {"ok": True, "db_ok": True},
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(body).encode("utf-8")
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_resp
    mock_cm.__exit__.return_value = False

    with patch.object(prom.urllib.request, "urlopen", return_value=mock_cm) as m_open:
        assert prom.main(["--url", "http://example.test/health"]) == 0
        m_open.assert_called_once()
    assert "alphaengine_health_ts_stack_ok 1" in capsys.readouterr().out


def test_main_url_fetch_failure_returns_1(capsys):
    with patch.object(
        prom.urllib.request,
        "urlopen",
        side_effect=prom.urllib.error.URLError("refused"),
    ):
        assert prom.main(["--url", "http://127.0.0.1:9/health"]) == 1
    assert "health_export_prom_metrics:" in capsys.readouterr().err


def test_main_url_non_object_json_returns_1(capsys):
    mock_resp = MagicMock()
    mock_resp.read.return_value = b"[]"
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_resp
    mock_cm.__exit__.return_value = False
    with patch.object(prom.urllib.request, "urlopen", return_value=mock_cm):
        assert prom.main(["--url", "http://stub/"]) == 1


def test_prometheus_alerts_example_covers_export_metrics():
    """告警示例中出现的 expr 指标须与导出脚本一致，避免 M1 运维抄规则后无数据。"""
    yml = (_REPO_ROOT / "docs/operations/alerting/prometheus-health-alerts.example.yml").read_text(
        encoding="utf-8"
    )
    for name in sorted(_EXPECTED_GAUGE_NAMES):
        assert name in yml, f"missing {name} in prometheus-health-alerts.example.yml"


def test_health_merged_body_to_prom_lines_happy():
    body = {
        "ok": True,
        "gateway_ok": True,
        "python_reachable": True,
        "python_health": {"ok": True, "db_ok": True},
    }
    lines = health_merged_body_to_prom_lines(body)
    text = "\n".join(lines)
    assert "alphaengine_health_ts_stack_ok 1" in text
    assert "alphaengine_health_python_db_ok 1" in text
    assert "alphaengine_health_python_merge_error 0" in text


def test_health_merged_body_degraded():
    body = {
        "ok": False,
        "gateway_ok": True,
        "python_reachable": True,
        "python_health": {"ok": False, "db_ok": False},
        "python_health_error": None,
    }
    lines = health_merged_body_to_prom_lines(body)
    text = "\n".join(lines)
    assert "alphaengine_health_ts_stack_ok 0" in text
    assert "alphaengine_health_python_db_ok 0" in text


def test_health_merged_body_upstream_error_flag():
    body = {
        "ok": False,
        "gateway_ok": True,
        "python_reachable": False,
        "python_health_error": "ECONNREFUSED",
    }
    text = "\n".join(health_merged_body_to_prom_lines(body))
    assert "alphaengine_health_python_merge_error 1" in text
    assert "alphaengine_health_python_db_ok 0" in text
