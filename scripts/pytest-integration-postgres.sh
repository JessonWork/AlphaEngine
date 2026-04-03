#!/usr/bin/env bash
# 仅跑 tests/integration 中 @postgres 标记（与 .github/workflows/ci.yml · postgres-integration 对齐）。
# 须已设置 ALPHAENGINE_TEST_DATABASE_URL（建议同时设置 DATABASE_URL）。
# 本地可先：docker compose -f infra/postgres/docker-compose.yml up -d
# 全量 CI（含 api-ts build / Web）：scripts/ci-with-local-postgres.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ -z "${ALPHAENGINE_TEST_DATABASE_URL:-}" ]; then
  echo "pytest-integration-postgres: 请设置 ALPHAENGINE_TEST_DATABASE_URL" >&2
  echo "  例：export ALPHAENGINE_TEST_DATABASE_URL=postgresql://ae_ci:ae_ci@127.0.0.1:5432/ae_ci" >&2
  echo "  一键全量：bash scripts/ci-with-local-postgres.sh" >&2
  exit 1
fi

exec uv run python -m pytest tests/integration -m postgres -v --tb=short "$@"
