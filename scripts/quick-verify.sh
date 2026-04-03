#!/usr/bin/env bash
# 快速门禁：不跑 PostgreSQL 集成、不跑 services/api-ts `tsc`（全量构建留给 ci.sh）。
# 覆盖 OpenAPI 双份镜像、Python 单元测、api-ts `npm test`（tsx 直跑）、Web Playwright 烟测（含 002 AC-I3.2）。
# 全量见：scripts/ci.sh；含 PG 集成见：scripts/ci-with-local-postgres.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

bash "$ROOT/scripts/check-openapi-mirror.sh"
uv run python -m pytest tests/unit -q
(
  cd "$ROOT/services/api-ts"
  npm ci
  npm test
)
(
  cd "$ROOT/apps/web"
  npx playwright test e2e/smoke.spec.ts
)

echo "quick-verify: OK"
