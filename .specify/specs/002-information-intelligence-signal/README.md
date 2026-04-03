# 特性包 002 — 信息 → 情报 → 信号（I²S 阶梯）

**分支建议**：`002-information-intelligence-signal`  
**状态**：核心实现已落地（管道 I2S、`/v1/signals` · `intelligence_summary`、`chain_signals` FK、Webhook 可选摘要、Playwright AC-I3.2、`scripts/quick-verify.sh` 含 **`api-ts` 单测**）；细节以 `tasks.md` / `acceptance.md` 为准  
**权威架构**：[ARCHITECTURE.md](../../../docs/architecture/ARCHITECTURE.md) §2～§3（四层价值流）；本包 **细化情报域内三级抽象**，不与「四层」叙事冲突。  
**母规格**：[001-alphaflow-platform](../001-alphaflow-platform/spec.md)（M-DATA / M-SIG / M-DEL 总览）

## 本包要解决什么

在 **001** 已定义的「情报事实 → 分析信号」之上，显式引入 **信息（Information）**、**情报（Intelligence）**、**信号（Signal）** 三阶：

1. **信息**：可引用、可审计的观测与结构化事实（**不发生**「该怎么做」的语义）。  
2. **情报**：在信息之上的 **判断性认知**（一致性、缺口、可信度、有效时间），**不等于**交易动作。  
3. **信号**：面向投递/策略/编排的 **可行动抽象**（强度、紧迫度、有效窗、与现有 `engine_signals` / `ScoredSignal` / `UnifiedSignalItem` 对齐）。

## 文件索引

| 文件 | 说明 |
|------|------|
| [spec.md](spec.md) | 用户故事、功能与非功能需求 |
| [research.md](research.md) | Phase 0：术语冻结与架构挂载点 |
| [plan.md](plan.md) | 技术方案、目录与分波交付 |
| [data-model.md](data-model.md) | 实体、字段、与现有表/类型的映射 |
| [tasks.md](tasks.md) | 依赖有序任务（T-100～） |
| [quickstart.md](quickstart.md) | 验证步骤与 Flag |
| [testing.md](testing.md) | 测试策略与命令 |
| [acceptance.md](acceptance.md) | Given/When/Then 验收矩阵 |
| [traceability.md](traceability.md) | FR-002-* → Task → AC |

## 与 001 的关系

- **不重复** 定义全平台 US-1～US-6；002 的验收 **增量** 挂载在 **情报/分析边界** 与 **Signal 契约可追溯性** 上。  
- **FR-S1**（Signal 契约）保持 001 为真源；002 增加 **情报产物** 与 **追溯字段**（可选 API 暴露，见 `tasks.md`）。

## 修订

| 日期 | 版本 | 摘要 |
|------|------|------|
| 2026-04-02 | 0.1 | 初版 Speckit 包（需求/计划/任务/测试/验收/追溯） |
| 2026-04-02 | 0.2 | I2S 闭环：`public_summary`、`chain_signals.intelligence_assessment_id`、Webhook、文档/验收 Gate 勾选 |
| 2026-04-02 | 0.3 | 交所 Webhook（`exchange_announcement`）与链上对称：可选根级 `intelligence_summary` |
| 2026-04-02 | 0.4 | `engine_fusion` Webhook 可选 `intelligence_summary`；`fusion_block` 带 `intelligence_assessment_id`（listing 侧 I2S） |
| 2026-04-02 | 0.5 | OpenAPI `0.1.14`：`WebhookOutboundPayload` / `Webhook*` 出站契约；集成测 `test_intelligence_assessment_pg.py` |
| 2026-04-03 | 0.6 | 测试夹具：`ensure_subscribers_table` + `pg_advisory_lock` 序列化 `TRUNCATE`（降死锁）；`testing.md` 环境说明 |
| 2026-04-03 | 0.7 | Playwright：**AC-I3.2** `smoke.spec.ts` mock `intelligence_summary`（列表 + 详情） |
| 2026-04-03 | 0.8 | **`scripts/quick-verify.sh`**：OpenAPI + 单元 + Web 烟测（业务迭代前轻量门禁） |
| 2026-04-03 | 0.9 | PG 集成：`pg_storage` 夹具补 `init_signals_db` + `ensure_subscribers_table`，与 `conftest.storage` 对齐 |
| 2026-04-03 | 1.0 | **`tests/pg_integration_schema`**：`ensure_integration_schema` 单真源；I2S 集成测去掉夹具已覆盖的冗余 `init_*` |
| 2026-04-03 | 1.1 | `quickstart.md` 0.3：`quick-verify` / PG `@postgres` / Webhook `engine_fusion`；M1 契约锁保证 **`quick-verify.sh`** 三件套 |
| 2026-04-03 | 1.2 | **`services/api-ts`**：`webhook-outbound.ts` + 单测，与 OpenAPI Webhook 契约对齐（订阅方 TS） |
| 2026-04-03 | 1.3 | **`@alphaengine/api-gateway/webhook-outbound`**：`package.json` `exports` 子路径 + 契约单测 |
| 2026-04-03 | 1.4 | 根目录 **`contracts/README.md`**：OpenAPI 索引、镜像校验、Webhook ↔ `api-ts` |
| 2026-04-03 | 1.5 | **`ARCHITECTURE.md` §9**：挂载 OpenAPI / Webhook 索引与 TS `webhook-outbound` |
| 2026-04-03 | 1.6 | **`PYTHON-PACKAGE-MAP.md`**：「契约与网关」表；`quickstart` 0.4 链到 `contracts/` |
| 2026-04-03 | 1.7 | 根 **`README`** 链 **`PYTHON-PACKAGE-MAP`**；`testing` 1.0 列 **`test_m1_ci_docs_contract`**；`traceability` 0.2 补遗说明 |
| 2026-04-03 | 1.8 | **`quick-verify`** 纳入 **`services/api-ts` `npm test`**（不跑 `tsc`）；文档与 M1 契约测试对齐 |
| 2026-04-03 | 1.9 | **`contracts/README`** / **`services/api-ts/README`**：索引 `quick-verify` 与本地测试命令 |
| 2026-04-03 | 2.0 | **`scripts/pytest-integration-postgres.sh`**：与 CI **`postgres-integration`** 对齐；根 README / `infra/postgres` / `testing` / `quickstart` 索引 |
| 2026-04-03 | 2.1 | 全仓导航：**`docs/PROJECT-GUIDE.md`**；根 README / `ARCHITECTURE` / `docs/specs` / `.specify/specs` 互链；M1 契约钉住 |
| 2026-04-03 | 2.2 | **代码地图** **`docs/CODEMAP.md`**（`core/harness` vs 顶层 `harness`、入口表、大体量模块 P0/P1）；与 GUIDE / PACKAGE-MAP / M1 互链 |
| 2026-04-03 | 2.3 | **架构收敛**：`core/harness` → **`harness/verification/`**；`api_server` / `Storage` / 单测已改导入 |
| 2026-04-03 | 2.4 | **`api_server` 减负**：`v1_envelope`、**`routers/harness_verification`**（H-2 三路由）；PACKAGE-MAP / CODEMAP 已更新 |
| 2026-04-03 | 2.5 | **T-060**：**`execution_intent_api`** + **`routers/execution_intents`**（`/v1/execution/intents*` 七路由） |
| 2026-04-03 | 2.6 | **API 层收尾**：**`unified_signals`**、**`routers/signals_feed`**；**`api_main`** / **`api_lifespan`** / **`api_middleware`** / **`api_auth`** / **`api_env`**；**`platform_agent_tools`**、**`strategy_backtest_api`**、**`agent_invoke_handlers`**、**`health_payload`**；**CODEMAP** / **PYTHON-PACKAGE-MAP** / 001 入口表与 `pyproject` 脚本对齐 |
