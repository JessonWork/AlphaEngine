# Testing — 002 information-intelligence-signal

> 与 Speckit **`/speckit.verify`** 对齐：本特性 **增量** 自动化测试；**不替代** [001 testing.md](../001-alphaflow-platform/testing.md) 全量门禁。

---

## 0. 环境约定（框架）

- **全仓导航**：[`docs/PROJECT-GUIDE.md`](../../../docs/PROJECT-GUIDE.md)（目录、命令矩阵、001/002 分层）。  
- **pytest**：须 `uv run python -m pytest` 或 **`bash scripts/pytest.sh`**（勿用系统全局 `pytest`）。`pyproject.toml` 默认 `-p no:postgresql`，避免无关全局插件干扰。  
- **PG 全量**：`bash scripts/ci-with-local-postgres.sh`；**仅 `@postgres` 集成**：`bash scripts/pytest-integration-postgres.sh`（须 `ALPHAENGINE_TEST_DATABASE_URL`）。CI job **`postgres-integration`** 等价于后者默认参数。  
- **`storage` 夹具**：`TRUNCATE` 前持有 **Pg advisory lock**（`tests/conftest.py`），多进程/多终端共用同一测库时降低死锁概率；仍建议专库 `ALPHAENGINE_TEST_DATABASE_URL`。  
- **`pg_storage`（管道快照集成）**：与 `conftest` 共用 **`tests/pg_integration_schema.ensure_integration_schema`**。  

---

## 1. 必跑（合并入常规 CI）

| 层级 | 命令 / 位置 | 覆盖 FR / AC |
|------|----------------|--------------|
| 单元 | `uv run pytest tests/unit/test_intelligence_assessment.py -q` | FR-002-N1, N2, N3, I4，AC-I1.x / I3 / I4 |
| 单元 | `uv run pytest tests/unit/test_v1_signals_contract.py -q` | AC-I3.1（`intelligence_summary`） |
| 单元 | `uv run pytest tests/unit/test_storage.py::test_chain_signal_emission_inherits_intelligence_assessment_id -q` | `chain_signals` FK |
| 单元 | `uv run pytest tests/unit/test_webhook_delivery.py -q` | Webhook `intelligence_summary` 可选字段 |
| 单元 | `uv run pytest tests/unit/test_m1_ci_docs_contract.py` | M1：`contracts/README`、`PYTHON-PACKAGE-MAP`、§9、`quick-verify`（含 **`api-ts` `npm test`**） |
| 回归 | `uv run pytest tests/ -q` 与 `./scripts/ci.sh` | 全局 + 001 契约 |
| 快速（无 PG · 不跑 `tsc`） | `bash scripts/quick-verify.sh` | OpenAPI + 单元 + **`services/api-ts` `npm test`** + Web 烟测（含 AC-I3.2） |
| E2E（002 · AC-I3.2） | `cd apps/web && npx playwright test e2e/smoke.spec.ts --grep AC-I3.2`（由 `ci.sh` 跑全量 `test:e2e`） | 详情 **`intelligence_summary`** |

---

## 2. 集成 / PG（可选）

| 场景 | 命令 | 前置 |
|------|------|------|
| 全部 `@postgres` 集成（与 CI 同式） | `ALPHAENGINE_TEST_DATABASE_URL=... bash scripts/pytest-integration-postgres.sh` | Docker PG 或任意可写 DSN |
| PG 表迁移与 CRUD / 摘要 / fusion FK | `ALPHAENGINE_TEST_DATABASE_URL=... uv run python -m pytest tests/integration/test_intelligence_assessment_pg.py -q` | T-111 |

---

## 3. 数据构造体例

- **Given**：mock `FactEnvelope` + 两行冲突 fact_ref  
- **When**：`agreement_from_facts` + `build_*_assessment`  
- **Then**：`source_agreement=conflict`；`confidence` ≤ 某上限  

- **Given**：`SIGNALX_I2S_ENABLED=1` 与最小 announcements  
- **When**：`run_exchange_listing_os_flow`（或抽取的纯函数）  
- **Then**：DB 存在 `intelligence_assessments` 行；`ActionableSignalView.confidence` 与 assessment 一致（容差规则在测试内固定）

---

## 4. 与 `acceptance.md` 的关系

| AC-ID | 测试引用 |
|-------|-----------|
| AC-I1.1 | `test_run_exchange_listing_phases_i2s_links_engine` |
| AC-I1.2 | `test_run_chain_listing_analysis_phases_i2s_links_scored` |
| AC-I2.2 | `test_save_intelligence_assessment_upsert_id_stable` |
| AC-I3.1 | `test_v1_signals_includes_intelligence_summary_when_present` |
| AC-I4.1 | `test_build_exchange_listing_degraded_caps_confidence_and_factor` |

---

**testing.md 版本**：1.0
