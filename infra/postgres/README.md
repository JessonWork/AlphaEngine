# 本地 PostgreSQL（集成测）

与 CI **Baseline** / **`postgres-integration`** 使用相同的库账号。当前 **全部 Python 单元/集成测** 均须可写 PostgreSQL（`Storage` 已仅支持 PG）。

```bash
docker compose -f infra/postgres/docker-compose.yml up -d
# 等待 healthy 后：
export ALPHAENGINE_TEST_DATABASE_URL=postgresql://ae_ci:ae_ci@127.0.0.1:5432/ae_ci
export DATABASE_URL=postgresql://ae_ci:ae_ci@127.0.0.1:5432/ae_ci
uv run python -m pytest tests/ -q
# 或仅集成快照：
uv run python -m pytest tests/integration/test_storage_pipeline_snapshots_postgres.py -v --tb=short
```

停止：`docker compose -f infra/postgres/docker-compose.yml down`

**一键全量回归（含 PG 集成测）**（在项目根执行）：

```bash
bash scripts/ci-with-local-postgres.sh
```

等价于：compose up → 导出 `ALPHAENGINE_TEST_DATABASE_URL` → `scripts/ci.sh`（`tests/integration` 下标记 **`@postgres`** 的用例将 **执行** 而非 skip）。

**仅跑 `@postgres` 集成**（与 `.github/workflows/ci.yml` · `postgres-integration` 同参；不启 api-ts / Web 全量）：

```bash
export ALPHAENGINE_TEST_DATABASE_URL=postgresql://ae_ci:ae_ci@127.0.0.1:5432/ae_ci
bash scripts/pytest-integration-postgres.sh
```

**注意**：请使用 `uv run python -m pytest` 或 `./scripts/pytest.sh`，勿依赖系统全局 `pytest`（可能加载与本项目无关的插件）。项目已在 `pyproject.toml` 默认禁用 `pytest-postgresql`。

`tests/integration/test_storage_pipeline_snapshots_postgres.py` 的 **`pg_storage`** 与 `tests/conftest` **`storage`**（`TRUNCATE` 前）均调用 **`tests/pg_integration_schema.py`** · **`ensure_integration_schema`**，便于与 I2S 等集成测 **共用同一测库** 时表结构齐全。
