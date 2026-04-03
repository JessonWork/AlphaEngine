# Feature Spec：001 — AlphaEngine 平台（全系统）

**分支建议**：`001-alphaflow-platform`  
**状态**：Baseline（随迭代更新）  
**权威产品文档**：[PRD-AlphaEngine.md](../../docs/product/PRD-AlphaEngine.md)  
**功能模块索引**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) §10  
**路线图与非目标**：见 PRD **§4**（原独立差距表已归档）  
**架构唯一正文**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md)（四层×三链×Harness、价值流、M-*、H-1/H-2）

---

## 1. 概述

构建 **AlphaEngine**：**Signal → Strategy →（可选）Execution** 的技术平台；用户经 **TS 网关 + Web**、**Telegram**、**Webhook** 等多入口消费同一事实与信号。**Python**（`core`/`harness`）负责采集、特征、信号、策略、回测；**Execution** 为可选闸门；**单一产品线**，无并行「第二项目」需求文档。

**与架构叙事对齐（须始终可读作同一故事）**：

- **价值流**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) **§3**：情报层 **可引用事实** → 分析层信号/策略/回测 → **风控横切** → 执行层（在授权内）；**B 链 Copilot** 编排与解释，**不得覆盖** 事实入库与门控（§5.4）。  
- **模块 ID**：本 spec 中 **M-\*** 与 **§10** 一致；**Runtime Harness** 对应 M-AGT（`/agent/invoke`、工具与配额）；**Assurance**（Replay/Simulation/Risk、H-1/H-2）按 **§11** 与 [PRODUCT-ITERATION.md](../../docs/architecture/PRODUCT-ITERATION.md) **P3.5 / P-8** 分期落地。  
- **契约**：Signal/策略/INTENT 字段与 **§9 横切契约** 一致；细节以 PRD **[§5](../../docs/product/PRD-AlphaEngine.md)** 与本包 `data-model.md`、`contracts/` 为准。

## 2. 用户故事（Epic 级）

| ID | 故事 | 优先级 | 模块 |
|----|------|--------|------|
| US-1 | 作为用户，我通过 **TS 网关** 访问只读 **Signal/公告** 数据，以便不在浏览器暴露 Python 密钥 | P0 | 边缘网关（`api-ts`）+ M-SIG（只读） |
| US-2 | 作为用户，我在 **Web 机会流** 中按链/类型筛选 Signal，并查看 **证据与 schema_version** | P1 | Frontend + M-SIG |
| US-3 | 作为 Pro 用户，我创建 **Strategy** 并查看 **回测摘要**（ROI/Sharpe/MaxDD），且回测使用与文档一致的 **特征版本** | P2 | M-STR + M-BT |
| US-4 | 作为 Pro 用户，我在 **半自动**模式下确认 **Execution INTENT** 后下单，且全程可审计 | P3 | M-EXE |
| US-5 | 作为用户，我使用 **Agent** 基于工具回答「链上/库内」问题，且回答可引用来源 | P2 | M-AGT |
| US-6 | 作为运营，我在 **AlphaEngine** 下同时提供 **Telegram** 与 **Web** 入口，且披露/密钥边界清晰 | P1 | M-DEL |

**验收交叉引用**（[`acceptance.md`](acceptance.md)）：**US-1** ↔ A-1.1～**A-1.5**（含经 TS 的 **`GET /v1/signals`** 在列表非空时对 **`UnifiedSignalItem.valid_to`** / **`signal_id`（ULID）** 的约定（**A-1.4**），及 **`POST /v1/harness/verification-traces`** 透传（**A-1.5**））；**US-2** ↔ **A-2.2**（Web 列表可展示 ULID 与 **有效窗口** `valid_from`→`valid_to`）。烟测脚本：`./scripts/verify-us1.sh`。

## 3. 功能需求（按模块）

### 3.1 M-DATA 数据系统

- **FR-D1** 支持多源采集：链上（EVM 优先）、交易所（Spot/Perp 指标按需）、事件（Listing/公告/X）。  
- **FR-D2** 数据分层：**Raw → Structured → Feature**；每层可审计批次与数据源。  
- **FR-D3** 采集作业须 **幂等 + 可重试**，失败率可观测。

### 3.2 M-FEAT 特征

- **FR-F1** 特征 **注册表**（名称、版本、依赖、所有者）。  
- **FR-F2** 特征值可关联 **entity + 时间**，支撑回测与线上对齐。

### 3.3 M-SIG 信号

- **FR-S1** Signal 符合 [PRD §5](../../docs/product/PRD-AlphaEngine.md) 与 OpenAPI（含 `schema_version`、`signal_id`（ULID）、**`valid_from`/`valid_to`**、`evidence`、`provenance`）；聚合只读形态见 **`UnifiedSignalItem`** 与 `GET /v1/signals`。  
- **FR-S2** 支持多种 **signal `type`**（Momentum/Flow/Event/SmartMoney/Risk）。  
- **FR-S3** P0 以 **Rule-based** 为主；统计/ML 须单独版本与评估记录。

### 3.4 M-STR 策略

- **FR-T1** 策略定义含入场/出场/仓位；表达式 **沙箱执行**。  
- **FR-T2** 策略生命周期：`draft | active | archived`。

### 3.5 M-BT 回测

- **FR-B1** 输出 ROI、Sharpe、Max Drawdown、Win Rate（定义口径见 `acceptance.md`）。  
- **FR-B2** 回测输入须 **锁定特征/策略版本**，或显式警告不完全一致。

### 3.6 M-EXE 执行（可选阶段）

- **FR-E1** 仅 **用户 API Key** 或 **已审批托管模式**（若启用）。  
- **FR-E2** **半自动**：超过阈值须 **用户确认**；记录 INTENT 状态机。

### 3.7 M-AGT Agent

- **FR-A1** Router 将请求路由到工具；工具调用 **可计费、可限流**。  
- **FR-A2** 禁止无来源的链上/交易事实陈述。

### 3.8 M-USR / M-COMM

- **FR-U1** 角色：Free / Pro / Institutional（权限矩阵见 PRD §5）。  
- **FR-C1** 订阅与用量 **可观测**（成本模型见 PRD §6）。

## 4. 非功能需求（摘录）

见 PRD §11、`constitution.md`：**可用性、延迟、可观测、国际化、灾备** 按阶段裁剪。

## 5. Review & Acceptance Checklist（规格评审）

- [x] 用户故事覆盖 **P0–P3** 与 **M-DEL 并存**  
- [x] 与 [ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) **无叙事冲突**（四层·三链·Harness、§3 价值流、§4 责任矩阵、§11 H-1/H-2 分期）  
- [x] Signal 契约与 PRD **§5** **无字段冲突**（见 `data-model.md` §4 对照）；且与 **§9**（`schema_version`、版本锁、INTENT、验证记录类型）方向一致  
- [x] Execution 为 **可选 epic**，且不默认托管资产；US-4 与 **§7、§11** 默认关闭实盘一致  
- [x] 每个 FR 在 `tasks.md` / [`traceability.md`](traceability.md) 可追溯到任务 ID，且可映射到 **§10 M-\***  
- [x] `acceptance.md` 对每个 US 有可测条件，并含 **架构不变量**（INV）与正文互证  

## 6. 实现对齐（工程快照）

> 便于审计：US/FR 与**当前**主路径对应；细节以 `plan.md` §2、`traceability.md` 为准。

| 模块 | 主要代码路径 |
|------|----------------|
| M-DATA | `core/intelligence/ingestion/scrapers/`、`fetchers/` |
| M-FEAT | `core/analysis/features/`（含 manifest / 注册） |
| M-SIG | `core/analysis/signals/`、API `GET /v1/signals` |
| M-STR | `core/analysis/strategies/` |
| M-BT | `core/analysis/backtest/` |
| M-EXE | `core/risk/`、`core/execution/`（INTENT FSM、守卫、`POST/GET /v1/execution/intents*`） |
| M-AGT | `services/api-ts` 透传；`core/api/api_server.py`（`POST /agent/invoke`、日配额）；Python 工具/Copilot 见 `harness/runtime/agent/` |
| 只读 HTTP 真源 | `core/api/api_server.py`（`create_app`）、`core/api/api_main.py`（`pyproject`：`alphaengine-api` → `core.api.api_main:main`；兼容 `signalx-api`） |
| TS 网关 | `services/api-ts` |
| 契约 | `specs/001-alphaflow-platform/contracts/openapi-ts.yaml`（当前 **0.1.10**） |

---

**修订记录**：见 `plan.md` 脚注；重大范围变更须同步 `docs/product/PRD-AlphaEngine.md`。  
**spec.md 版本**：1.5（§2 验收交叉引用 A-1.4/1.5、A-2.2；FR-S1 明示 valid_to/ULID）

任务级锚点见 `tasks.md` 文末 **实现锚点（任务 ↔ 代码）** 表。
