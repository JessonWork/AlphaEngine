#!/usr/bin/env python3
"""
将 TS 网关合并后的 GET /health JSON 转为 Prometheus textfile 行（G-04 / M1）。

用法：
  ALPHAENGINE_HEALTH_URL=http://127.0.0.1:3000/health \\
    uv run python scripts/health_export_prom_metrics.py

或仅校验本地 JSON（不入库网络）：
  uv run python scripts/health_export_prom_metrics.py --stdin < /tmp/health.json

可与 node_exporter `textfile_collector` 或 cron + 重定向配合，供 Prometheus 抓取。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any


def _gauge(name: str, help_text: str, value: float) -> list[str]:
    return [
        f"# HELP {name} {help_text}",
        f"# TYPE {name} gauge",
        f"{name} {value}",
    ]


def _truthy_to_gauge(v: Any) -> float:
    if v is True:
        return 1.0
    if v is False:
        return 0.0
    return 0.0


def health_merged_body_to_prom_lines(body: dict[str, Any]) -> list[str]:
    """TS /health 合并响应 → Prometheus exposition 行（无 EOF 换行要求由调用方处理）。"""
    lines: list[str] = []
    ph = body.get("python_health")
    nested_py_ok = (
        _truthy_to_gauge(ph.get("ok")) if isinstance(ph, dict) else 0.0
    )

    lines += _gauge(
        "alphaengine_health_ts_gateway_ok",
        "TS /health gateway_ok (1 if true).",
        _truthy_to_gauge(body.get("gateway_ok")),
    )
    lines += _gauge(
        "alphaengine_health_ts_stack_ok",
        "TS /health full-stack ok (Python reachable and upstream reports healthy).",
        _truthy_to_gauge(body.get("ok")),
    )
    lines += _gauge(
        "alphaengine_health_python_reachable",
        "TS could reach Python /health HTTP.",
        _truthy_to_gauge(body.get("python_reachable")),
    )
    lines += _gauge(
        "alphaengine_health_python_db_ok",
        "Python /health db_ok (0 if missing or false).",
        _truthy_to_gauge(ph.get("db_ok")) if isinstance(ph, dict) else 0.0,
    )
    lines += _gauge(
        "alphaengine_health_python_upstream_ok",
        "Python /health ok field (nested).",
        nested_py_ok,
    )
    err = body.get("python_health_error")
    lines += _gauge(
        "alphaengine_health_python_merge_error",
        "1 if python_health_error present on TS /health.",
        1.0 if err not in (None, "") else 0.0,
    )
    return lines


def _fetch_json(url: str, timeout_s: float = 8.0) -> dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read().decode("utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("health JSON root must be object")
    return data


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Export TS /health to Prometheus textfile metrics.")
    p.add_argument(
        "--stdin",
        action="store_true",
        help="Read single JSON object from stdin instead of HTTP.",
    )
    p.add_argument(
        "--url",
        default=os.environ.get("ALPHAENGINE_HEALTH_URL", "http://127.0.0.1:3000/health"),
        help="TS GET /health URL (default env ALPHAENGINE_HEALTH_URL or localhost:3000).",
    )
    args = p.parse_args(argv)

    try:
        if args.stdin:
            body = json.load(sys.stdin)
            if not isinstance(body, dict):
                raise ValueError("stdin JSON must be object")
        else:
            body = _fetch_json(args.url)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError) as e:
        print(f"health_export_prom_metrics: {e}", file=sys.stderr)
        return 1

    for line in health_merged_body_to_prom_lines(body):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
