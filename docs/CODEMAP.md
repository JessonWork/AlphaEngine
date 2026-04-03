# AlphaEngine — 代码地图与梳理说明

> **用途**：在 **`PROJECT-GUIDE.md`**（流程与规格）之上，回答「**改需求该打开哪个文件**」「**哪几块最该拆**」「**两个 harness 怎么回事**」。  
> **架构嫌长**：先打开 **[ARCHITECTURE.md](architecture/ARCHITECTURE.md)** 阅读 **§1.1 极简视图**，再下钻 §2。  
> **维护**：移动主干模块或大幅拆分文件后，请更新本节路径与体量数据（可用 `wc -l` 自测）。

---

## 1. `harness` 包结构（先读）

| 子包 / 目录 | 路径 | 职责 |
|-------------|------|------|
| **`harness.verification`** | `harness/verification/` | **H-2**：`trace_kind` 规范化、`replay`/`simulation` **payload** 归并与可选强校验；**`api_server` 与 `Storage` 共用** |
| **`harness.runtime`** | `harness/runtime/` | **Agent / LLM** 编排、工具循环、简报等 |
| **场景库（物理目录）** | `harness/assurance/scenarios/` | 示例 JSON 与 README（**不是** Python 包名 `harness.assurance`） |
| **`core`** | `core/` | 主域：情报、分析、`core/api`、执行/风控等 |

**导入**：`from harness.verification.assurance import ...`，`from harness.verification.replay_payload import ...`，`from harness.runtime.agent...`。已移除旧路径 **`core.harness`**。

---

## 2. 主入口（运行与调试）

| 入口 | 模块 / 路径 | 说明 |
|------|----------------|------|
| CLI（Bot + 调度） | `core/cli.py` | `alphaengine` / `signalx` 控制台脚本 |
| 只读 HTTP API | **`core/api/api_main.py`**（脚本入口）+ **`api_server.create_app`** + `core/api/routers/` 及 `unified_signals.py` 等 | `pyproject`：`alphaengine-api` / `signalx-api` → **`core.api.api_main:main`**。**H-2** → `routers/harness_verification`；**T-060** → `execution_intents`；公告/多表 feed/统一信号 → **`signals_feed`**；策略回测 → **`strategies_backtests`**；Agent → **`agent_invoke`**；`/health` → **`health`** |
| Web 控制台（Python 侧若仍用） | `core/api/web_console.py` | 与 `apps/web` 前端配合看 README |
| 采集管道 | `core/intelligence/ingestion/pipeline.py`、`scheduler.py` | 交所/链上轮询与任务 |
| 持久化 | `core/intelligence/storage/storage.py`、`signals_schema_pg.py` | `Storage`、PG DDL |
| 002 情报评估 | `core/intelligence/assessment/` | `builder`、`models`、`view_map`、`public_summary` |
| Telegram | `core/intelligence/delivery/bot.py` | 命令与推送（体量较大） |
| H-2 留痕与 payload | `harness/verification/` | `assurance.py`、`replay_payload.py`（API 与 `Storage` 共用） |
| Runtime Agent | `harness/runtime/agent/` | 平台 Agent、简报、工具循环 |
| TS 网关 | `services/api-ts/src/` | Fastify 转发 Python；`webhook-outbound.ts` |
| 前端 | `apps/web/src/App.tsx` | 机会流等（单体较大，宜按 feature 渐进拆） |

---

## 3. 按域速查（`core/` 内）

| 域 | 路径 | 典型内容 |
|----|------|----------|
| 情报采集 | `intelligence/ingestion/` | `scrapers/`、`fetchers/`、`pipeline.py` |
| 情报归一 | `intelligence/normalization/` | `parser.py`、`models.py` |
| 情报投递 | `intelligence/delivery/` | `bot.py`、`webhook_delivery.py`、`digest.py` |
| 分析 / 信号 | `analysis/signals/` | `scoring.py`、`engine.py`、`fusion.py` |
| 策略 / 回测 | `analysis/strategies/`、`analysis/backtest/` | JSON-Logic、`placeholder_kernel` 等 |
| 流程编排 | `flows/` | 如上所 listing、`intent_execution` 等 |
| 领域模型 | `domain/` | 订单、风险、事实等结构化类型 |
| 执行与风控 | `execution/`、`risk/`、`decision/` | INTENT、闸门、连接器占位 |
| 平台/支撑 | `platform/`、`support/`、`payments/` | 审计、所 adapter、支付看守等 |
| 结构信封 | `fabric/envelope.py` | 与情报管道协作的事实封装 |

---

## 4. 大体量模块（拆分优先级建议）

以下为便于排期的 **技术债坐标**（行数约值为单次快照，拆分前先 `wc -l` 复核）：

| 优先级 | 文件 | 量级（约） | 说明 |
|--------|------|------------|------|
| P0 | `core/intelligence/storage/storage.py` | ~3000+ 行 | `Storage` 方法聚集地；宜按 **表域/能力** 拆 mixin 或子模块（如 announcements / signals / assessments） |
| — | `core/api/` 装配层（已拆） | 工厂 ~60 行 | 原大体量 **`api_server`** 已拆：`api_main`（uvicorn）、`api_lifespan`、`api_middleware`、`api_auth`、`api_env`、各 **`routers/*.py`**、**`unified_signals`**、**`platform_agent_tools`** 等；详见 **PACKAGE-MAP §入口** |
| P1 | `apps/web/src/App.tsx` | ~1500+ 行 | 按 **页面/机会流/设置** 拆组件与 hooks |
| P1 | `core/intelligence/delivery/bot.py` | ~1000 行 | 按 **命令处理器 / 推送模板** 拆模块 |
| P2 | `core/intelligence/ingestion/pipeline.py` | ~600 行 | 可读性尚可；若继续涨，按 **交所 / 链上** 拆阶段函数 |

**原则**：优先保证 **行为不变 + 单测/集成仍存在**；每步小 PR，避免与功能开发混在一起。

---

## 5. 测试与契约（代码侧）

| 类型 | 位置 |
|------|------|
| 单元 / 默认集成路径 | `tests/unit`、`tests/integration`（`@postgres` 须 DSN） |
| PG 集成 DDL 单真源 | `tests/pg_integration_schema.py`（`ensure_integration_schema`） |
| 文档/脚本契约 | `tests/unit/test_m1_ci_docs_contract.py` |
| OpenAPI 双份镜像 | `scripts/check-openapi-mirror.sh`；YAML 在 `contracts/schemas/` 与 `.specify/.../contracts/` |

---

## 6. 相关文档

| 文档 | 说明 |
|------|------|
| [PROJECT-GUIDE.md](PROJECT-GUIDE.md) | 目录、命令、001/002、团队约定 |
| [architecture/PYTHON-PACKAGE-MAP.md](architecture/PYTHON-PACKAGE-MAP.md) | 与 ARCHITECTURE 对齐的包级映射 |
| [architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md) | 四层·三链·Harness |

---

**文档版本**：1.1 · `core/harness` 已并入 **`harness/verification/`**（2026-04-03）。
