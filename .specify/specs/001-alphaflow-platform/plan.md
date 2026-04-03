# Technical Plan — 001-alphaflow-platform

**Constitution**：[`.specify/memory/constitution.md`](../../.specify/memory/constitution.md)  
**Spec**：[`spec.md`](spec.md)  
**对齐架构**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md)、[PRODUCT-ITERATION.md](../../docs/architecture/PRODUCT-ITERATION.md)

**叙事约束（唯一架构正文）**：价值流与模块划分以 **ARCHITECTURE.md** 为准 — **四层**（情报·分析·执行·风控横切）、**三链**（A 事实 / B Copilot / C 执行）、**Harness**（Runtime：网关与 `/agent/invoke`；Assurance：回测/Replay/H-1 留痕，见 **§11** 与迭代 **P3.5 / P-8**）。本 Plan 的「Wave / 目录映射」是该叙事的工程投影，不另起一套故事。

---

## 1. 技术栈

| 层 | 选型 | 备注 |
|----|------|------|
| Frontend | **Vite + React**（见 `research.md` 已关闭 R-04） | `apps/web` 只读列表首版 |
| API + Agent | Node 20+，Fastify（`services/api-ts`） | 扩展鉴权、Agent、`POST /agent/invoke` |
| Compute | Python 3.11+ | 顶层包 **`core`** / **`harness`**；`core/analysis/*`、`core/risk/`、`core/execution/` |
| API（过渡） | FastAPI（入口 `core.api.api_main:main`，`create_app` 在 `api_server.py`；脚本 `alphaengine-api`） | TS 代理 `/v1/*`、`POST /agent/invoke`、INTENTS |
| 存储 | **PostgreSQL**（`DATABASE_URL`，事实层默认）→ Redis（限流/缓存等，按负载）→ 时序/OLAP | SQLite 仅单测/迁移脚本；ClickHouse 见 PRD 阶段 4+ |
| 消息/队列 | 待定 | 回测与重采集建议引入 |

## 2. 模块 → 代码映射（落地）

| 模块 | 主要路径 |
|------|----------|
| M-DATA | `core/intelligence/ingestion/scrapers/`、`fetchers/`；ingest 见 `ingestion/ingest.py`；编排见 `ingestion/pipeline.py`、`scheduler.py` |
| M-FEAT | `core/analysis/features/` |
| M-SIG | `core/analysis/signals/`；存储见 `core/intelligence/storage/` |
| M-STR | `core/analysis/strategies/` |
| M-BT | `core/analysis/backtest/` |
| M-EXE | `core/risk/` + `core/execution/`；HTTP `POST/GET /v1/execution/intents*`（半自动 INTENT；实盘仍门禁） |
| M-AGT | `services/api-ts` 透传；Python `core/api/api_server.py`（`POST /agent/invoke`、配额 `_enforce_agent_turn_quota`）；LLM 见 `harness/runtime/agent/` |

## 3. 契约（Contracts）

- **HTTP**：`contracts/README.md` — OpenAPI 以 **TS 对外层** 为真源；Python 内部 API 另册。  
- **Signal JSON**：`schema_version` 与 PRD-AlphaEngine §5；逻辑见 `data-model.md`。

## 4. 分阶段交付（与 Speckit 任务波次对齐）

1. **Wave A**：TS 网关稳定 + `spec.md` 中 US-1 可测。  
2. **Wave B**：Web 机会流 US-2 + Signal 表/视图。  
3. **Wave C**：Strategy + Backtest US-3。  
4. **Wave D**：Agent US-5。  
5. **Wave E**：Execution US-4 — INTENT API + 守卫 + `live_trading_allowed()` 默认关；与 **ARCHITECTURE §7、§11**（H-1/H-2、默认不接实盘）一致（**独立合规评审**仍须 PRD §12；生产可成交路径须 P3.5+ 或书面豁免）。

## 5. 风险与缓解

- **双轨复杂性**：TS 与 Python API 并存期 → `PRODUCT-ITERATION` 双轨判据。  
- **回测/线上不一致** → `feature_manifest_hash` 强制锁版本。  
- **合规**：Execution 前须完成 PRD §12 披露与 INTENT 设计评审。

## 6. 观测与导出（FR-C1）

- **单一附录**：`permissions-matrix.md` **附录 A** 定义事件名与建议字段；Plan 不重复罗列。  
- **落地顺序**：先 **结构化日志**（已有 `billing.agent_turn`）→ 聚合 → 对接计费/大盘。  
- **TS 网关**：后续可在 Fastify `onResponse` 钩子打 `billing.api_request`（须脱敏）。

## 7. 下一阶段迭代（剩余需求 · 摘要）

> **详细排期与 Sprint 模板**：[`docs/product/ITERATION-PLAN.md`](../../../docs/product/ITERATION-PLAN.md) **§6**。  
> **Spec 001 任务表**已全部勾选；本节只列 **工程/产品仍有差距** 的跟踪项。

| 优先级 | 剩余主题 | 建议波次 | 退出信号（概略） |
|--------|----------|----------|------------------|
| **P0（治理）** | `constitution.md` 法务/TL 终审（`SPEC-SYNC` 待人工复查） | 发版前 | 终审纪要；SPEC-SYNC 勾选 |
| **P1（安全）** | 浏览器 **不长期嵌入** 生产 API Key：`VITE_*` 仅为 PoC；BFF 会话或等价 | P1 收口 · `ARCHITECTURE.md` §5.3 | 生产 Web 无长效明文 Key；文档与渗透结论一致 |
| **P2（Harness）** | **P3.5 加深**：H-1 与 INTENT `confirm` 默认策略、Replay/Simulation **场景库**与 `payload` 规范对齐 | P3.5 · 盒 3+ | 可演示端到端留痕；H-2 关联字段齐全 |
| **P3（运维）** | CI 可选 **PG job**、`/health`（含 `python_health` / 管道轮次）**告警规则**与 Runbook | P5 前置 | 流水线 +  On-call 可执行 |
| **P4（Agent）** | `POST /agent/invoke` **`chat`** 模式：会话、审计、配额与滥用面 | P2+ | 契约 + pytest +（可选）e2e |
| **—** | **P6 实盘**：仅合规（PRD §12）与 `live_trading_allowed()` 双控后单独立项 | 禁止默认排入常规 Sprint | 立项文档 + 豁免/门禁登记 |

---

**Plan 版本**：1.5 · 增加 §7 剩余需求摘要；指向 `ITERATION-PLAN.md` §6  
**对齐 constitution**：`/specify/memory/constitution.md`（终审见 §7 表 · P0 治理）
