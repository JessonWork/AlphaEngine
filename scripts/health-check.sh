#!/usr/bin/env bash
# 探活：`python`（默认）→ Python 只读 API `/health`；`ts` → TypeScript 网关合并 `/health`；
# `all` → 先 Python 后 TS（任一步失败则 exit 1）。
set -euo pipefail

_py_health() {
  local base="${SIGNALX_PYTHON_API_BASE:-http://127.0.0.1:8787}"
  base="${base%/}"
  local url="${base}/health"
  local json
  if ! json="$(curl -sS --max-time "${SIGNALX_HEALTH_CURL_TIMEOUT:-8}" "$url")"; then
    echo "无法连接 ${url}。请先在本机启动 API，例如：" >&2
    echo "  uv run alphaengine-api" >&2
    echo "（并确认 .env 中 SIGNALX_API_PORT 与上文 BASE 一致）" >&2
    return 1
  fi
  if [[ -z "${json// }" ]]; then
    echo "GET ${url} 返回空响应，请确认进程已监听 ${base}" >&2
    return 1
  fi
  printf '%s\n' "$json" | python3 -m json.tool
}

_ts_health() {
  local base="${SIGNALX_TS_URL:-http://127.0.0.1:3000}"
  base="${base%/}"
  local url="${base}/health"
  local json
  if ! json="$(curl -sS --max-time "${SIGNALX_HEALTH_CURL_TIMEOUT:-8}" "$url")"; then
    echo "无法连接 TS ${url}。请先启动 services/api-ts，并设 SIGNALX_TS_URL（若端口非 3000）。" >&2
    return 1
  fi
  if [[ -z "${json// }" ]]; then
    echo "GET ${url} 返回空响应" >&2
    return 1
  fi
  printf '%s\n' "$json" | python3 -m json.tool
}

target="${1:-python}"
case "$target" in
  python|py)
    _py_health
    ;;
  ts|gateway)
    _ts_health
    ;;
  all|both)
    echo "=== Python ${SIGNALX_PYTHON_API_BASE:-http://127.0.0.1:8787}/health ==="
    _py_health
    echo ""
    echo "=== TS ${SIGNALX_TS_URL:-http://127.0.0.1:3000}/health ==="
    _ts_health
    ;;
  -h|--help)
    echo "用法: $0 [python|ts|all]"
    echo "  python  默认；SIGNALX_PYTHON_API_BASE"
    echo "  ts      TypeScript 网关；SIGNALX_TS_URL（默认 http://127.0.0.1:3000）"
    echo "  all     两者依次探测"
    exit 0
    ;;
  *)
    echo "未知参数: $target（使用 python | ts | all；或 --help）" >&2
    exit 1
    ;;
esac
