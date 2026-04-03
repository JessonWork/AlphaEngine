#!/usr/bin/env bash
# 统一经 uv 调用 pytest（与 CI 一致，避免系统全局 pytest + 外来插件）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
exec uv run python -m pytest "$@"
