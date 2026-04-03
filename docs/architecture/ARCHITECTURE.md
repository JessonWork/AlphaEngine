# AlphaEngine 架构

> **本文档为仓库内唯一架构叙事**（价值模型、拓扑、模块、金融级约束）。**产品名**与本仓需求 **[PRD-AlphaEngine.md](../product/PRD-AlphaEngine.md)** 一致，即为 **AlphaEngine** 单产品线（可多入口：Web / Telegram / API）。  
> **不得**再新增与本文并行的第二套架构故事；新设计须标明挂载章节。  
> **全仓梳理入口**（物理目录、日常命令、PRD·001·002 分层）：[**PROJECT-GUIDE.md**](../PROJECT-GUIDE.md) · **代码地图**：[**CODEMAP.md**](../CODEMAP.md)  
> **迭代排期与 P-1～P-8**：[PRODUCT-ITERATION.md](PRODUCT-ITERATION.md) · **Python 子路径**：[PYTHON-PACKAGE-MAP.md](PYTHON-PACKAGE-MAP.md) · **执行层草案**：[EXECUTION-LAYER-DESIGN.md](EXECUTION-LAYER-DESIGN.md)  
> **目标 Monorepo 物理树（演进参考）**：[TARGET-REPO-LAYOUT.md](TARGET-REPO-LAYOUT.md) — 与 §5.2 现状映射对照；**迁入须走迭代计划**，禁止与本文叙事分叉。  
> **Spec**： [.specify/memory/constitution.md](../../.specify/memory/constitution.md)

---

## 1. 系统定义（System definition）

**在情报到可审计执行意图的全链路上，用同一套可版本化契约，把多源事实、分析决策、风控闸门与（可选的）交易所执行工程接到一起的 AI Native 金融执行层** — 不是「模型插件集合」，也不是「无闸门、不可证明」的自动系统。

### 1.1 极简视图（日常开发 · 降低复杂度）

> **用途**：§2 的「四层 · 三链 · Harness」用于 **权限/合规/评审** 与长期演进；**多数功能开发**可先只记本节三条线，避免被完整矩阵绑架。  
> **不替代 §2**：一旦涉及「谁能写事实」「是否可成交」「Harness 证明义务」，必须回到 §2～§4 与 §11。

**三条线（与代码主干对齐）**

1. **数据与信号**：多源采集 → 归一/入库（`core/intelligence/`）→ 评分与统一信号（`core/analysis/signals/` 等）→ **只读契约**（`GET /v1/signals` 等，`core/api/`，OpenAPI 在 `contracts/`）。**一条 Storage、一条 API 契约**，不要在业务层再造第二套「信号定义」。
2. **人机与投递**：Web（`apps/web/`）、TS 网关（`services/api-ts/` 转发 Python）、Telegram/Webhook（`core/intelligence/delivery/`）都是 **同一后台的不同皮肤**；默认不包含互相矛盾的业务规则。
3. **智能体与受控执行**：Agent / 工具 / INTENT / Replay（**`harness/runtime/`**、**`harness/verification/`**（H-2 载荷）、`core/risk/`、`core/execution/`）在 **默认关闸门** 前提下存在；不上实盘就不必理解全部状态机，但 **不得** 在投递层绕开事实门控写库。

**刻意保留的「复杂」在哪里（为何不一刀切掉）**

- **风控与资金相关语义**需要可证明的细分（§2～§4、H-1/H-2），简化叙事 **不等于** 删掉闸门与留痕。  
- **`harness`** 下 **并列子包**：**`harness.verification`**（纯函数式契约，API/Storage 共用）与 **`harness.runtime`**（Agent 编排）；路径与职责见 **[CODEMAP.md](../CODEMAP.md) §1**、**[PYTHON-PACKAGE-MAP.md](PYTHON-PACKAGE-MAP.md)**「Harness」节。

```mermaid
flowchart LR
  subgraph L1["① 数据与信号"]
    IN[采集入库] --> SG[评分与统一信号]
  end
  subgraph L2["② 契约与入口"]
    SG --> API[Python API / OpenAPI]
    API --> UI[Web / TS 网关 / Bot / Webhook]
  end
  subgraph L3["③ 受控执行可选"]
    AG[Agent · INTENT · Harness] -.-> API
  end
```

---

## 2. 统一本体（四层 · 三链 · Harness）

### 2.1 三轴总览（Unified ontology）

| 维度 | 回答的问题 | 备注 |
|------|------------|------|
| **四层** | 我们提供哪些 **产品能力**？ | 情报 → 分析 → 执行；**风控横切** |
| **三链** | **谁有权写事实、谁仅 Copilot、谁触达交易所**？ | 权限控制面；与四层正交，见 §4 矩阵 |
| **Harness** | 如何 **编排 AI**，如何 **跨层观察、验证与约束**？ | **第三轴**；Runtime（调度）+ Assurance（验证） |

> **关键句**：**Harness 是本系统唯一被授权「跨层观察、记录与验证」的控制中枢**。缺少 Assurance 闭环时，系统可调通，但对资金方 **不可证明可靠**；**H-1**（§11.1）定义进入 **可成交执行** 前的最低验证义务。

### 2.2 四层详述（产品能力）

| 层 | 英文 | 范畴 | 要点 |
|----|------|------|------|
| **1. 情报层** | Intelligence | 链上；公告；社交 | 采集 → 结构化入库；**门控与档位由管道 + 配置决定**（非 LLM） |
| **2. 分析层** | Analysis | 市场理解；机会发现；策略生成 | 特征/信号/策略/回测；Agent **编排与解释**，不得 **覆盖** 库内事实主键与时间 |
| **3. 执行层** | Execution | 智能路由；拆单；多交易所 | 可选；默认 **不接托管、不默认实盘**；受控 API / INTENT |
| **4. 风控层** | Risk | 仓位；评估；实时干预 | **横切** 分析与执行；硬规则优先于模型 |

**数据流**：情报 → 分析 → 风控闸门 → 执行（在授权内）。

### 2.3 三链（控制面）

| 链 | 职责 | 落在哪些层 |
|----|------|------------|
| **A. 情报事实链** | 采集、入库、档位、推送门控 | **情报层**为主 → **分析层** |
| **B. 认知链（Copilot）** | 对话、工具、配额；受控写（如回测） | **分析层**人机接口；不触达事实门控 |
| **C. 执行链** | INTENT → 校验 →（可选）交易所 | **风控** + **执行层** |

### 2.4 Harness 轴（验证与调度）

| 形态 | 职责 | 典型能力 |
|------|------|----------|
| **Runtime Harness** | 安全 **调度** 模型与工具 | 多轮 tool、配额、网关、`/agent/invoke` 等 |
| **Assurance Harness** | **验证与证明** | Replay、执行仿真、风险指标、对标、场景库 |

---

## 3. 主价值流与可控性闭环（Value flow）

### 3.1 正向路径

情报层产出 **可引用事实** → 分析层产出 **信号、策略版本与评估** → **风控层**硬闸门 → 执行层 **路由与落单**。Copilot **不**改写事实门控。

### 3.2 可证明闭环

须有 **执行/仿真 → 验证 → 反馈 → 策略或参数修正**，且 **留痕（H-2）**。

```mermaid
flowchart TB
  subgraph L1["① 情报层"]
    IN[链上 / 公告 / 社交 → 入库]
  end
  subgraph L2["② 分析层"]
    AN[特征 · 信号 · 策略 · 回测]
    RH["Runtime Harness"]
  end
  subgraph L4["④ 风控层"]
    RK[限额 · INTENT · 紧急制动]
  end
  subgraph L3["③ 执行层"]
    EX[路由 · 拆单 · 多交易所]
  end
  subgraph HA["Assurance"]
    AS[Replay · Simulation · Risk]
  end
  IN --> AN
  RH -.-> AN
  AN --> RK
  RK --> EX
  EX --> AS
  AS -.H-1/H-2.-> RK
  AS -.反馈.-> AN
```

```mermaid
flowchart LR
  F1[事实] --> F2[分析] --> F3[风控] --> F4[执行]
  F4 --> V[Harness 验证]
  V --> FB[反馈与修订]
  FB --> F2
```

---

## 4. 责任矩阵（层 × 链 × 仓）

**同一逻辑单元只对应一个主格**；跨格须经 **文档化 API / INTENT**，禁止隐式耦合。

| 层 / 域 | A 情报事实链 | B 认知链 | C 执行链 | 主要目录 |
|---------|----------------|----------|----------|----------|
| **① 情报** | **主责** | 只读 | — | `intelligence/`（`scrapers/`、`fetchers/`、`runtime/`、`delivery/`）、`core/storage` |
| **② 分析** | 消费 | **主责** Copilot | — | `analysis/`（`scoring/`、`llm/`）、`api` |
| **④ 风控** | — | 不替规则裁决 | **主责** INTENT | INTENT API、`execution/` 守卫、TS 策略 |
| **③ 执行** | — | 不直连所 | **主责** 落单 | `execution/`、`services/execution-*`（未来） |
| **Harness** | 场景/Replay | Runtime | Assurance **H-1** | `harness/runtime/`、`harness/verification/`（H-2）、`analysis/scoring/backtest/`、仿真与审计存储 |

---

## 5. 运行时拓扑（Runtime topology）

### 5.1 逻辑分层示意

```
┌──────────────────────────────┐
│        Frontend (Web)         │  apps/web
└─────────────┬────────────────┘
              │ HTTPS / WebSocket
┌─────────────▼────────────────┐
│   API + Agent (TS)            │  services/api-ts
└─────────────┬────────────────┘
              │ HTTP / gRPC / mTLS
┌─────────────▼────────────────┐
│ Analysis (Python)             │  analysis/scoring、analysis/llm
└─────────────┬────────────────┘
┌─────────────▼────────────────┐
│ Intelligence (Python)         │  intelligence/runtime、scrapers、fetchers、delivery
└─────────────┬────────────────┘
┌─────────────▼────────────────┐
│ Storage                       │  **PostgreSQL**（主库）→ Redis（可选）→ 时序/OLAP …
└─────────────┬────────────────┘
┌─────────────▼────────────────┐
│ Execution（可选）             │
└──────────────────────────────┘
```

### 5.2 物理映射

| 逻辑层 | 目录 / 进程 | 说明 |
|--------|-------------|------|
| Frontend | `apps/web/` | 经 TS 鉴权；勿在公网嵌入 Python `SIGNALX_API_KEY`（见 §5.3） |
| API + Agent | `services/api-ts/` | 对外主网关 |
| Analysis | `core/analysis/`（`features`、`signals`、`strategies`、`backtest`、`evaluation`）；Agent 见 `harness/runtime/agent/` | 特征、信号、策略、回测 |
| Intelligence | `core/intelligence/`（`ingestion/`、`normalization/`、`storage/`、`delivery/`） | 采集管道、调度、投递 |
| Foundation | `core/foundation/` | 配置、国际化、订阅偏好 |
| Python HTTP（过渡） | `core.api.api_server` | TS 可反向代理 `/v1/*`（脚本 `alphaengine-api`） |
| Storage | **仅 `DATABASE_URL`（PostgreSQL）**；pytest 使用 **`ALPHAENGINE_TEST_DATABASE_URL` / `DATABASE_URL`** 指向可写测库；演进见 §6 | |
| Execution | 无默认实盘 | 见 [EXECUTION-LAYER-DESIGN.md](EXECUTION-LAYER-DESIGN.md) |

### 5.3 浏览器与 Python API Key

- `SIGNALX_API_KEY` / `SIGNALX_API_KEYS`：**服务端密钥**，仅 TS/BFF 携带；**不得**打入公网前端包。  
- `VITE_ALPHAENGINE_API_KEY`（兼容 `VITE_SIGNALX_API_KEY`）：仅 **PoC / 受信开发机**；不纳入默认 CI 生产构建。  
- 对齐：Spec T-022；`constitution.md` §2。

### 5.4 Agent 与信号边界

- **入库、档位、推送门控**：仅 **Python 管道 + 配置**。  
- **TS Agent**：对话、工具、计费；**不得**用 LLM 覆盖事实库 URL/时间/token。  
- **`/research`**：过渡期保留；长期建议 TS → Python research_toolkit 单一边界。

---

## 6. 存储演进（Storage）

| 阶段 | 建议 | 用途 |
|------|------|------|
| **1** | **PostgreSQL**（默认） | 事件、订阅、信号、幂等、INTENT 等事实表（`core/intelligence/storage`）；SQLite 仅 **迁移源 / 单测** |
| **2** | Redis | 限流、会话、锁、缓存（API 限流等已可选 Redis） |
| **3** | Postgres 强化域 | 多租户账户、订单账本、审计扩展（随产品分表） |
| **4+** | 时序 / OLAP / Feature Store | 按需 |

---

## 7. Execution 层（摘要）

- **默认**：不托管、不默认代下单。  
- 扩展：独立 `services/execution-*`，密钥与审计独立，经受控 API 对接。

---

## 8. 落地阶段（与 PRODUCT-ITERATION 对齐）

1. **P0**：`api-ts` + `GET /v1/*` 代理  
2. **P1**：Web + TS 鉴权  
3. **P2**：`POST /agent/invoke` 等工具契约  
4. **P3**：Python 内部服务化  
5. **P3.5**：Harness 最小集（**H-1** 工程门槛）  
6. **P4**：Feature/Strategy/Backtest 同源  
7. **P5**：存储按 §6 升级  
8. **P6**：Execution（须 **C 链、P-7、P-8、H-1/H-2**）

Assurance 扩展：见 [ALPHAENGINE-ENGINEERING-BACKLOG.md](../product/ALPHAENGINE-ENGINEERING-BACKLOG.md)。

---

## 9. 横切契约（Contracts）

须挂载 **Harness 验证记录（H-2）**：

- `schema_version`  
- `feature_manifest_hash`、策略 `strategy_id` + version  
- **INTENT** 状态机  
- 验证记录类型：Replay | Simulation | Risk Check  

字段级以 **PRD-AlphaEngine §5 / Spec 001** 为准。

**OpenAPI 工程索引**（TS 网关路径、只读 API、`UnifiedSignalItem`、**002 出站 Webhook** `WebhookOutboundPayload` 等）：仓库根 **[`contracts/README.md`](../../contracts/README.md)**（`schemas/openapi-ts.yaml`；与 `.specify/specs/001-alphaflow-platform/contracts/` 双份须一致，见 **`./scripts/check-openapi-mirror.sh`**）。TS 订阅方 Webhook 类型：**`services/api-ts`** · **`@alphaengine/api-gateway/webhook-outbound`**。

---

## 10. 功能模块（M-*）

### 10.1 纵向技术分层

| 层级 | 形态 | 职责 | 位置 |
|------|------|------|------|
| 1 | Web/App | 只接 TS | `apps/web/` |
| 2 | TS | API、Agent | `services/api-ts/` |
| 3 | Python | Feature→Signal→Strategy→Backtest | `analysis/scoring/`、`analysis/llm/` |
| 4 | Python | 数据采集与投递 | `intelligence/scrapers/`、`intelligence/fetchers/`、`intelligence/runtime/`、`intelligence/delivery/` |
| 5 | 存储 | DB/缓存/OLAP | `data/*.db` |
| 6 | 执行（可选） | INTENT | `execution/` |

### 10.2 四层产品叙事 × 模块

| 产品层 | 模块 / 目录 |
|--------|----------------|
| Intelligence | M-DATA → M-DEL |
| Analysis | M-FEAT、M-SIG、M-STR、M-BT；M-AGT + `analysis/llm/` |
| Execution | M-EXE |
| Risk | 跨 M-STR / M-EXE / TS |

### 10.3 三链 × 层级

| 链 | 层级 |
|----|------|
| A 事实链 | 层4→层3→存储→M-DEL |
| B 认知链 | 层2 + `analysis/llm` |
| C 执行链 | 风控 + 层6 M-EXE |

### 10.4 横向 M-*

| ID | 名称 | 依赖 |
|----|------|------|
| M-DATA | 数据系统 | 层4+5 |
| M-FEAT | 特征 | 层3-5 |
| M-SIG | 信号 | 层3+M-FEAT |
| M-STR | 策略 | 层3+M-SIG |
| M-BT | 回测 | 层3+M-FEAT |
| M-EXE | 执行 | 层6+2 |
| M-AGT | Agent | 层2→3 |
| M-USR | 用户 | 2+5 |
| M-COMM | 商业 | 2+后台 |
| M-DEL | 投递 | `intelligence/delivery/`（与 `analysis/llm/` 解耦：触达用户 vs Copilot） |

### 10.5 现状 vs 规划

| 模块 | 已有 | 规划 |
|------|------|------|
| M-DATA | `intelligence/scrapers`、`intelligence/fetchers` | Raw→Feature SLA、更多源 |
| M-FEAT | `analysis/scoring/features`、`feature_manifest_hash` | Feature Store |
| M-SIG | `analysis/scoring`、`GET /v1/signals` | 类型统一 |
| M-STR | strategy 沙箱 | 组合与风控模板 |
| M-BT | backtest API | 内核、Walk-forward |
| M-EXE | intents、`live_trading_allowed` | 适配、独立进程 |
| M-AGT | `/agent/invoke` | Router、计费 |
| M-DEL | Bot、Webhook | 与 Web 区分 |

Spec（AlphaEngine 工程分解包；目录名 `001-alphaflow-platform` 为历史标识）：`.specify/specs/001-alphaflow-platform/`。
**002**（信息→情报→信号，`IntelligenceAssessment`、管道 I2S、可选 `GET /v1/signals` 字段 `intelligence_summary`）：`.specify/specs/002-information-intelligence-signal/`。

### 10.6 模块依赖图

```mermaid
flowchart TB
  WEB[Web] --> API[REST/WS]
  WEB --> AGT[Agent Router]
  API --> SG[M-SIG]
  AGT --> SG
  AGT --> ST[M-STR]
  SG --> FE[M-FEAT]
  ST --> SG
  BT[M-BT] --> FE
  BT --> ST
  DT[M-DATA] --> DB[(DB)]
  FE --> DB
  SG --> DB
  ST --> DB
  ST --> EX[M-EXE]
  SG -.-> EX
```

---

## 11. 金融级强制（H-1、判据、波次）

### 11.1 H-1 / H-2

| # | 原则 |
|---|------|
| **H-1** | **可成交路径门禁**：进入 **production-eligible**（真实所、`live_trading_allowed()` 为真或 PRD 等同）的意图，须 **至少一条 Harness 验证留痕**：**Replay**、**Simulation** 或 **Risk Check**。未满足则 **不得** 进入可成交状态。 |
| **H-2** | **验证可审计**：记录须关联 **`feature_manifest_hash`、策略 version、`intent_id`**；禁止仅以对话为证。 |

**工程门槛**：[PRODUCT-ITERATION.md](PRODUCT-ITERATION.md) **P3.5**；「生产执行就绪」须 P3.5 或 **书面豁免**。

### 11.2 判据（上线前须能回答）

1. 事实血缘与配置版本？  
2. 违规谁拒绝？（风控 + 状态机）  
3. 能否重放？  
4. 执行成本是否入账？  
5. **H-1 能否落实？**（否 → 不得宣称承载真实资金）

### 11.3 与波次关系

- **P0–P2**：Runtime 为主，A/B 链。  
- **P3.5**：Assurance 底线，**支撑 H-1**。  
- **P6**：须 **P-8、H-1/H-2、P-7、C 链**。

---

## 12. 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| 2.1 | 2026-04 | Python 包 **物理重组**：`intelligence/`（采集·管道·投递）、`analysis/`（scoring·llm）；§4、§5、§10 路径已更新；长期目录见 [TARGET-REPO-LAYOUT.md](TARGET-REPO-LAYOUT.md) |
| 2.0 | 2026-04 | **合并** UNIFIED / CHARTER / SYSTEM-ARCHITECTURE / FUNCTIONAL-MODULES 为唯一正文 |
