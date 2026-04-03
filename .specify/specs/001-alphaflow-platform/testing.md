# Testing — 001-alphaflow-platform

> 与 Speckit **`/speckit.verify`** 理念对齐：自动化命令 + 可选 UI 验证；本文件为 **单一测试入口说明**。  
> **架构支撑**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) **§3.2（可证明闭环）** — 当前测试集应至少支撑 **版本锁**（`feature_manifest_hash`、策略/回测）、**INTENT 状态机**、**默认关闭实盘** 等工程事实；**Assurance Harness** 全量（Replay/H-1 校核）随 **P3.5 / P-8** 与 Backlog 扩展，本文件随新增用例更新。

## 1. 自动化（必跑）

| 层级 | 命令 | 门禁 |
|------|------|------|
| Python 单元/集成 | `uv run pytest tests/ -q`（须 **`ALPHAENGINE_TEST_DATABASE_URL` / `DATABASE_URL`** 连可写 PG；CI 见 workflows） | PR 合并前 |
| PG 管道快照集成 | **`ALPHAENGINE_TEST_DATABASE_URL`**（或 **`ALPHAENGINE_PG_TESTS_USE_DATABASE_URL=1`** + **`DATABASE_URL`**）：`uv run pytest tests/integration/test_storage_pipeline_snapshots_postgres.py -q` | 与基线 CI 同 job 内 PG |
| `/v1/signals` 契约形 | `uv run pytest tests/unit/test_v1_signals_contract.py -q`（T-033） | 与 OpenAPI `UnifiedSignalItem` 同参（含 `valid_to`） |
| 全量 + 网关 + Web 构建 + Playwright + OpenAPI 镜像 | 项目根 `./scripts/ci.sh`（含 `check-openapi-mirror.sh`、`npx playwright install chromium`） | PR 合并前 |
| TS 网关编译 + 集成测 | `cd services/api-ts && npm run build && npm test`（mock `fetch`，T-052） | 已含于 `ci.sh` |
| 契约/冒烟 | `quickstart.md` §US-1、`./scripts/verify-us1.sh`（含经 TS 的 `valid_to` / harness） | 发版前 |

## 2. 按模块映射

| 模块 | 测试位置 | 说明 |
|------|-----------|------|
| M-DATA | `tests/test_scrapers_*.py`、`test_geckoterminal.py` 等 | 新 ingest 源可平行加 `test_*` |
| M-SIG | `tests/test_signal_engine*.py`、`test_signals.py` | |
| M-STR | `tests/test_strategy_t040.py`、`test_strategy_sim.py` | T-040 |
| M-BT | `tests/test_backtest_t041.py`、`test_backtest_t044.py`；API `test_api_server.py::test_v1_backtests_create_and_get` | T-041+ |
| M-EXE | `tests/test_execution_intent_t060.py`、`test_execution_intent_fsm.py`、`test_execution_policy.py`、`test_execution_adapter_protocol.py` | T-060；A-4.x |
| M-AGT | `services/api-ts/test/agent-proxy.test.ts`；`tests/test_api_server.py`（invoke / `submit_backtest` / quota）；`tests/test_storage_agent_daily.py`；`tests/test_agent_tool_t052.py`；`tests/test_research_agent.py` | T-050～T-052 |

## 3. E2E / Browser（可选）

- **`apps/web`**：手动验证 **机会流** 与 **Agent 工具** 标签、`POST /agent/invoke`。`./scripts/ci.sh` 已在 **`apps/web`** 内执行 **`npm run build`**、**`npx playwright install chromium`** 与 **`npm run test:e2e`**（`127.0.0.1:4174` preview）。**无头 Linux CI** 若缺系统库：`cd apps/web && npx playwright install-deps chromium`（或官方 `--with-deps` 指引）。单独调试：`cd apps/web && npx playwright install chromium && npm run test:e2e`。
- 产物 `playwright-report/`（若 `npx playwright show-report`）或自定义 `VERIFICATION_REPORT.md`。

## 4. 与 `acceptance.md` 的关系

- **AC 表格**：定性/业务验收。  
- **本文件**：定量命令与目录约定。  
- 发布 checklist：两者均需更新勾选状态。

**testing.md 版本**：1.6（显式对齐 `ARCHITECTURE.md` §3.2 与分期 Assurance）
