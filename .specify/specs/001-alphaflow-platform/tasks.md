# Tasks — 001-alphaflow-platform（依赖有序 · Speckit 格式）

> **格式**：`- [ ] [TASK-ID] [P] [US-*] [FR-*] 描述` — `[P]` 并行；**FR 全表**见 [`traceability.md`](traceability.md)。  
> **执行**：完成任务后勾选；重大变更回溯 `spec.md` / `plan.md`。  
> **架构**：任务描述中的 **M-\***、网关分层与 Execution 闸门须与 [ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) **§5（拓扑）、§10（M-\*）、§11（H-1/H-2）** 可读作同一叙事；禁止引入与「四层·三链·Harness」矛盾的隐含第三套说法。

---

## Phase 0 — Setup（环境与基线）

- [x] [T-001] [FR-D3] `./scripts/ci.sh`：`check-openapi-mirror` + `pytest` + `services/api-ts`（build + test）+ `apps/web`（build + Playwright）  
- [x] [T-002] [P] 文档：`README.md` 指向 `specs/` 与 **001-alphaflow-platform**  
- [x] [T-003] [FR-A1] `specs/001-alphaflow-platform/contracts/`（OpenAPI + 对齐表，见 contracts/README）

---

## Phase 1 — Foundational（跨模块基础）

- [x] [T-010] [US-1] [FR-S1][FR-A1] `services/api-ts`：`GET /health`、`GET/POST /v1/*`、`POST /agent/invoke` + `npm test`（mock fetch）  
- [x] [T-011] [P] [US-1] [FR-S1] 环境变量矩阵：根目录 `.env.example`（网关 / Agent）与 `apps/web/.env.example`（`VITE_*`）  
- [x] [T-012] [P] `research.md`：R-02（DSL）已关闭并指向 `jsonlogic_sandbox`  
- [x] [T-013] [P] [FR-D2][FR-D3] `data-model.md` §1.7：与 `intelligence/scrapers/`、`intelligence/fetchers/` 衔接与 batch 约定  
- [x] [T-014] [P] [FR-U1] `permissions-matrix.md` 与 PRD §5 对齐声明（角色 × 能力）  
- [x] [T-015] [P] [FR-C1] 附录 A + `plan.md` §6；字段与 `billing.agent_turn` 等代码线索对齐

---

## Phase 2 — User Story US-1（经 TS 访问只读数据）

- [x] [T-020] [US-1] [FR-S1][FR-A1] 契约：`openapi-ts.yaml` 0.1.x + `python-v1-alignment.md` 与网关/Python 同步维护  
- [x] [T-021] [US-1] [FR-S1] 验收：`./scripts/verify-us1.sh`（health、announcements、signals[+`valid_to`/`signal_id`]、harness、agent、401 对照）  
- [x] [T-022] [P] [US-1] [FR-S1] 安全：`docs/architecture/ARCHITECTURE.md` §5.3（`VITE_SIGNALX_API_KEY` 仅 PoC）  

---

## Phase 3 — User Story US-2（Web 机会流）

- [x] [T-030] [US-2] [FR-S2][FR-D1] `apps/web` Vite+React；**机会流 / Agent 工具** 标签；`GET /v1/signals` + 单条详情；**Agent 页** `POST /agent/invoke`（三工具表单，对齐 Backlog **F-03** 雏形）  
- [x] [T-031] [US-2] [FR-S1][FR-S2][FR-D1] `GET /v1/signals` 与 `GET /v1/signals/{source}/{row_id}` Python + TS 透传；OpenAPI `UnifiedSignalItem`  
- [x] [T-032] [P] [US-2] [FR-S1][FR-S2] UI：feed/链筛选、evidence、Flow/Event 标签（T-071）  
- [x] [T-033] [US-2] [FR-S1] `tests/test_v1_signals_contract.py`；Playwright 烟测可选（`testing.md`）  

---

## Phase 4 — User Story US-3（Strategy + Backtest）

- [x] [T-040] [US-3] [FR-T1][FR-T2][FR-S3] `strategies` + `jsonlogic_sandbox` + `test_strategy_t040.py`  
- [x] [T-041] [US-3] [FR-B1][FR-B2] `backtest_runs` + OKX/合成内核 `placeholder_kernel` · `test_backtest_t041.py`  
- [x] [T-042] [P] [US-3] [FR-B2][FR-F1][FR-F2] `feature_manifest_hash` 8～256；`metrics_json`  
- [x] [T-043] [US-3] [FR-B1][FR-T2] `POST/GET /v1/backtests` + TS 透传；OpenAPI `Backtest*`  
- [x] [T-044] [P] [US-3] [FR-B1] 测试：`pytest` 覆盖回测内核 happy path + 边界（见 `test_backtest_t044.py`、`test_strategy_sim.py` 扩展）  
- [x] [T-045] [US-3] [FR-F1] FeatureDefinition **注册表**首版（`core.analysis.features` + JSON 加载 + `feature_manifest_hash`；见 `test_feature_registry_t045.py`）

---

## Phase 5 — User Story US-5（Agent）

- [x] [T-050] [US-5] [FR-A1][FR-A2][FR-S2] 实现 `POST /agent/invoke`：Router stub + `search_signals` + `list_feature_definitions` + **`submit_backtest`**（同步内核，同 `POST /v1/backtests`；对齐 Backlog A-02）  
- [x] [T-051] [P] [US-5] [FR-A1][FR-C1] 配额：`SIGNALX_AGENT_DAILY_LIMIT_PER_KEY` + `api_agent_daily`（按 Key 指纹；与 `plan` 钩子等后续扩展）  
- [x] [T-052] [US-5] [FR-A1][FR-A2] 测试：`services/api-ts` mock `fetch` 的 `npm test`；`tests/test_storage_agent_daily.py`；`tests/test_api_server.py::test_agent_invoke_daily_quota_429`；`tests/test_agent_tool_t052.py`  

---

## Phase 6 — User Story US-4（Execution，可选闸门）

- [x] [T-060] [US-4] [FR-E2] INTENT 状态机 + `execution_intents` + `POST/GET /v1/execution/intents*`；**PRD §12 实盘披露仍为产品必跑项**；`live_trading_allowed()` 默认不接交易所  
- [x] [T-061] [US-4] [FR-E1][FR-E2] `ExecutionAdapter` Protocol + `dry_run` 约定；[EXECUTION-LAYER-DESIGN.md](../../docs/architecture/EXECUTION-LAYER-DESIGN.md) — **无实盘**  
- [x] [T-062] [P] [US-4] [FR-E1] 同上文档 §2：审计字段与密钥托管原则；**无 KMS 实现**  

---

## Phase 7 — User Story US-6（与 Telegram 情报线并存）

- [x] [T-070] [US-6] [FR-S2] 产品文案：`docs/product/WEB-BOT-DUAL-ENTRY.md`；`README.md` 链入  
- [x] [T-071] [P] [US-6] [FR-S2][FR-S3] Web 机会流：`Flow` / `Event` 标签 + 图例 + `title` 口径（`apps/web`）  

---

## Phase 8 — Polish

- [x] [T-080] [P] [`SPEC-SYNC.md`](SPEC-SYNC.md) 交叉检查清单（spec / plan / tasks / acceptance / traceability）  
- [x] [T-081] 更新 `acceptance.md` 勾选状态与遗留项（v1.7 在 v1.6 基础上含 A-1.4/1.5 与 A-2.2 有效窗口；架构 INV + Web Agent + PRD §9.3 + `ci.sh`）  
- [x] [T-090] [FR-D3] **D-01 雏形**：表 `ingest_runs` + `Storage.ingest_*`；`intelligence/runtime/ingest.retry_async`；日报 `digest_telegram` 按 digest 时区**日历日**幂等（`SIGNALX_DIGEST_IDEMPOTENCY`，默认开）  
- [x] [T-091] **业务闭环 · 反馈 SLI**：表 `user_feedback`（PG + SQLite）+ `Storage.feedback_insert`；Telegram 私聊 **`/feedback`**（可选分类词 + 正文）；`SIGNALX_ADMIN_CHAT_IDS` 抄送摘要；`tests/unit/test_storage_feedback.py`  

---

## 依赖关系（摘要）

`T-001→T-010→T-020→T-030`；`T-045` 建议在 `T-040` 前或与 `T-042` 并行；`T-040` 建议在 `T-031` 后；**实盘上线**仍须 PRD §12 与运维 policy 双控；`T-050` 可与 `T-032` 并行。

---

## 实现锚点（任务 ↔ 代码 · 单一审计表）

> 合并或改路由后须同步本表与 `contracts/`、`SPEC-SYNC.md`。Python 顶层包：`core` / `harness` / `apps`（发行名 `alphaengine`）。

| 任务 | 实现（主路径） | 自动化证据 |
|------|----------------|------------|
| T-001 | `./scripts/ci.sh`（OpenAPI 双份校验、pytest、api-ts、`apps/web`+Playwright） | 本脚本 |
| T-003 / T-020 | `contracts/schemas/openapi-ts.yaml`、`python-v1-alignment.md`（与 `.specify/.../contracts/` 镜像） | `./scripts/check-openapi-mirror.sh`；TS build |
| T-010 / T-021 | `services/api-ts/src/`；`scripts/verify-us1.sh` | `npm test`；verify 脚本 |
| T-011 | 根 `.env.example`；`apps/web/.env.example` | 人工 |
| T-030～T-032 | `apps/web/src/App.tsx` | `ci.sh` 内 build + `test:e2e` |
| T-031 | `core/api/api_server.py` · `get_unified_signal`（`GET /v1/signals/{scored\|engine}/{row_id}`） | 同 T-033 |
| T-033 | `tests/unit/test_v1_signals_contract.py` | pytest |
| T-040 | `core/analysis/strategies/jsonlogic_sandbox.py`；`core/intelligence/storage/storage.py` · `strategy_*` | `test_strategy_t040.py` |
| T-041～T-044 | `core/analysis/backtest/`；`core/api/api_server.py` · `/v1/backtests` | `test_backtest_t041.py`、`test_backtest_t044.py`、`test_api_server.py` |
| T-045 | `core/analysis/features/registry.py` | `test_feature_registry_t045.py` |
| T-050～T-052 | `core/api/api_server.py` · `POST /agent/invoke`、配额 | `tests/unit/test_api_server.py`、`test_agent_tool_t052.py`；api-ts `npm test`；`verify-us1.sh` |
| T-060～T-062 | `core/execution/`；`core/api/api_server.py` · `/v1/execution/intents*` | `test_execution_*.py` |
| T-070 / T-071 | `docs/product/WEB-BOT-DUAL-ENTRY.md`；`App.tsx` | acceptance US-2/US-6 |
| T-090 | `core/intelligence/storage/storage.py` · `ingest_*`；`core/intelligence/delivery/digest.py`；`core/intelligence/runtime/ingest.py` | `test_storage_ingest.py`、`test_digest_idempotency.py`、`test_ingest_retry_async.py` |
| T-091 | `signals_schema_pg` · `user_feedback`；`storage.py` · `feedback_insert`；`delivery/bot.py` · `/feedback`；`foundation/i18n.py` | `test_storage_feedback.py` |
| H-2 最小留痕 | `harness/verification/assurance.py` · `normalize_harness_trace_kind`；`Storage.harness_trace_insert` | `tests/unit/test_harness_h2_trace.py`、`test_harness_assurance.py` |

**tasks 版本**：2.2（T-091 用户反馈 SLI）
