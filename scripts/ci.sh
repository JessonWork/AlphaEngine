#!/usr/bin/env bash
# T-001：本地/CI 一键基线（pytest + OpenAPI 镜像校验 + TS + Web build + Playwright）
# pytest 默认参数见 pyproject.toml（含禁用全局 pytest-postgresql）；等价单行：./scripts/pytest.sh
# 全链路烟测（须 Python API + TS 同时起）：./scripts/verify-us1.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

"$ROOT/scripts/check-openapi-mirror.sh"

uv run python -m pytest "$@"

(cd "$ROOT/services/api-ts" && npm ci && npm run build && npm test)
(
  cd "$ROOT/apps/web"
  npm ci
  # G-02：生产构建不得以内联 VITE_* Key 且未开 BFF 的方式通过（本 CI 环境通常无 Key，此开关防回归）
  VITE_ENFORCE_NO_BROWSER_KEY=1 npm run build
  npx playwright install chromium
  npm run test:e2e
)

echo "ci.sh: OK (pytest + openapi mirror + api-ts + web build + playwright)"
