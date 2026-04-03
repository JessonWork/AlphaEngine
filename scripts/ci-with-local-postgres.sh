#!/usr/bin/env bash
# 拉起 infra/postgres/docker-compose.yml（与 CI 同 ae_ci 凭证），设置 ALPHAENGINE_TEST_DATABASE_URL，
# 再执行 scripts/ci.sh（pytest 将跑满 PG 集成测，不再 skip）。
#
# 前提：本机已安装 Docker / docker compose v2。
# 结束可不关库（便于重复跑）；需要释放端口时：
#   docker compose -f infra/postgres/docker-compose.yml down
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE="$ROOT/infra/postgres/docker-compose.yml"
cd "$ROOT"

if ! command -v docker >/dev/null 2>&1; then
  echo "ci-with-local-postgres: 需要 docker" >&2
  exit 1
fi

docker compose -f "$COMPOSE" up -d

# 等待 Postgres 可连（最多 ~30s）
for _i in $(seq 1 30); do
  if docker compose -f "$COMPOSE" exec -T postgres pg_isready -U ae_ci -d ae_ci >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
if ! docker compose -f "$COMPOSE" exec -T postgres pg_isready -U ae_ci -d ae_ci >/dev/null 2>&1; then
  echo "ci-with-local-postgres: Postgres 未在约定时间内就绪" >&2
  exit 1
fi

export ALPHAENGINE_TEST_DATABASE_URL="${ALPHAENGINE_TEST_DATABASE_URL:-postgresql://ae_ci:ae_ci@127.0.0.1:5432/ae_ci}"
export DATABASE_URL="${DATABASE_URL:-$ALPHAENGINE_TEST_DATABASE_URL}"

echo "ci-with-local-postgres: PG DSN 已设置，运行 ci.sh …"
bash "$ROOT/scripts/ci.sh" "$@"
