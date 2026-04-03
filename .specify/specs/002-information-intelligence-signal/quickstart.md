# Quickstart — 验证 002（I²S）规格与后续实现

> **当前**：核心任务已合入；以下为 **可执行** 最小验证（本地/CI）。

## 1. 文档一致性（评审）

1. 阅读 [spec.md](spec.md) 与 [research.md](research.md)，确认术语与 [ARCHITECTURE.md](../../../docs/architecture/ARCHITECTURE.md) **无冲突**（**§9** 含 OpenAPI / Webhook 索引）。  
2. 打开 [data-model.md](data-model.md)，对照 `core/intelligence/storage/signals_schema_pg.py` 列名习惯。  
3. 检查 [traceability.md](traceability.md)：每个 **FR-002-*** 均有 **Task** 与 **Acceptance**。  
4. 契约入口：[contracts/README.md](../../../contracts/README.md)、包映射 [PYTHON-PACKAGE-MAP.md](../../../docs/architecture/PYTHON-PACKAGE-MAP.md)「契约与网关」。

## 2. 实现后的最小验证

| 步骤 | 命令 / 操作 | 期望 |
|------|----------------|------|
| 快速 | `bash scripts/quick-verify.sh` | OpenAPI 镜像 + 单元 + **`services/api-ts` `npm test`** + Web 烟测（含 **AC-I3.2**） |
| 单元 | `uv run python -m pytest tests/unit/test_intelligence_assessment.py -q` | 全绿 |
| 单元 | `uv run python -m pytest tests/unit/test_v1_signals_contract.py tests/unit/test_webhook_delivery.py -q` | API / Webhook 摘要 |
| PG 集成（可选） | `ALPHAENGINE_TEST_DATABASE_URL=postgresql://… bash scripts/pytest-integration-postgres.sh`（或同等 `pytest tests/integration -m postgres`） | I2S / 管道快照等 |
| 回归 | `./scripts/ci.sh` | 全绿（含 `api-ts` + 全量 Playwright） |
| 验收 | 对照 [acceptance.md](acceptance.md) **AC-I1.1～AC-I4.1** | 勾选 |

**Webhook（002）**：`kind=exchange_announcement`、`chain_signal`、**`engine_fusion`** 均可选根级 **`intelligence_summary`**（与 `GET /v1/signals` 子集同形）；仅当管道写入 `intelligence_assessments` 且本事件有关联 id 时出现。

## 3. Feature Flag

- 管道联调：`SIGNALX_I2S_ENABLED=1`（见 [plan.md](plan.md) Wave I2）。

**quickstart.md 版本**：0.4
