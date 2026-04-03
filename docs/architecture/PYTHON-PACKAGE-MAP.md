# Python 包与目标架构层的映射

> **全仓目录与命令一览**（含 `apps/web`、`services/api-ts`、`contracts/`）：先读 [**PROJECT-GUIDE.md**](../PROJECT-GUIDE.md)。**代码入口、双 harness 说明、大体量模块**：[**CODEMAP.md**](../CODEMAP.md)。

可安装顶层包为 **`core`**（核心域）、**`harness`**（Runtime Harness / Agent）、**`apps`**（入口包装）。与 **[ARCHITECTURE.md](ARCHITECTURE.md) §5.2**、**[TARGET-REPO-LAYOUT.md](TARGET-REPO-LAYOUT.md)** 一致。  
发行名：**`alphaengine`**（`pyproject.toml`）；控制台脚本 **`alphaengine`** / **`alphaengine-api`** / **`alphaengine-web`**（保留 `signalx*` 别名）。

## Intelligence（情报层 · M-DATA / M-DEL）

路径均在仓库根 **`core/intelligence/`** 下。

| 路径 | 职责 |
|------|------|
| `intelligence/ingestion/scrapers/` | 交易所公告页 / API |
| `intelligence/ingestion/fetchers/` | 链上（GeckoTerminal）、X（Apify）、OKX 公开 K 线等 |
| `intelligence/ingestion/pipeline.py`、`scheduler.py`、`ingest.py` | 采集管道、调度、D-01 重试 |
| `intelligence/normalization/` | `models`、`parser`（schema 标准化） |
| `intelligence/storage/` | 事实持久化（`Storage`）；生产 **PostgreSQL**，SQLite 仅测试/迁移（`db_compat`） |
| `intelligence/delivery/` | Telegram、日报、Webhook、静默窗 |
| `intelligence/assessment/` | **002 I²S**：`IntelligenceAssessment`、builder、`view_map`、与 `engine_signals` / `scored_signals` 可选 FK；规格 `.specify/specs/002-information-intelligence-signal/` |

### 采集管道与可观测（盒 1 · M-DATA）

**唯一详细说明**：`core/intelligence/ingestion/pipeline.py` 顶部模块文档（入口、幂等、错误语义）。下表为索引 + 调度层约定。

| 契约项 | 说明 |
|--------|------|
| **入口** | `run_pipeline(storage, bot)`：按 `FETCHERS` 逐所抓取；单所异常只记健康，**不**向上抛出。`run_chain_pipeline(storage, bot, gecko_fetcher=…, apify_token=…, kol_usernames=…)`：Gecko 主路径；可选 Apify X；链任务前检查 Gecko 退避。 |
| **调度** | `ingestion/scheduler.py` · `start_scheduler()`：`BackgroundScheduler` 注册 `exchange`（间隔 `scrape_interval_minutes`）、`chain`（间隔 `chain_interval_minutes`，若 `SIGNALX_GECKO_TERMINAL_ENABLED=0` 则 job 内直接 return）、可选 `digest`（Cron，`digest`/`both` 模式）。各 job 内 `asyncio.run(...)` 跑异步管道。 |
| **幂等** | 公告：`save_announcement` URL 去重。作业级：`ingest_runs` + `ingest_mark_*`（如 `delivery/digest`）。`ingestion/ingest.py` · `retry_async`：**仅** HTTP/I/O 重试，不替代去重键。 |
| **健康面** | `Storage.record_fetch_health` → `source_health`；**退避**：`SIGNALX_FETCH_BACKOFF` 非 0 时 `backoff_until`，`fetch_should_skip_backoff`；Bot `/status` 与 Python **`GET /health`** 同源摘要。另：**`set_pipeline_*_round_snapshot`** → `bot_metadata`，Python `/health` 返回 **`pipeline_exchange_round`** / **`pipeline_chain_round`**（字符串与体积截断见 **`api/health_payload.health_pipeline_round_snapshot`**）。**TS 网关** `GET /health`：探测上游 Python `/health`；**`gateway_ok`** 恒 `true`（网关已响应）；**`ok`** 为全栈健康；完整上游 JSON 在 **`python_health`**（契约 **`HealthGatewayTs` 0.1.10+**）。 |

## Analysis（分析层 · M-FEAT / M-SIG / M-STR / M-BT）

路径在 **`core/analysis/`** 下（已去掉中间 `scoring/` 目录名）。

| 路径 | 职责 |
|------|------|
| `analysis/signals/scoring.py` | 链上 / X 评分与档位 |
| `analysis/signals/engine.py` | 交易所域结构化信号 |
| `analysis/signals/fusion.py` | 上所 + 链上融合 |
| `api/unified_signals.py`、**`routers/signals_feed`** · **`GET /v1/signals?signal_id=`** | **M-SIG**：`UnifiedSignalItem`；**`signal_id`** 按 **`public_signal_id`** 解析（先 scored 后 engine），返回 **`item`** envelope；列表/合并逻辑在同模块 |
| `foundation/signal_ids.py` | **`new_public_signal_ulid()`**：`scored_signals` / `engine_signals` 入库与迁移回填 |
| `analysis/signals/event_priority.py` | 即时推送优先级档位 |
| `analysis/strategies/` | 策略 DSL 沙箱（JSON-Logic 子集） |
| `analysis/features/registry.py` | FeatureDefinition 与 `feature_manifest_hash` |
| `analysis/backtest/` | 回测内核与 `run_backtest_placeholder` |
| `analysis/evaluation/` | 策略评估占位（与 Assurance 对齐） |

### 特征集 ↔ 回测契约（盒 2 · M-FEAT / M-BT）

| 步骤 | 说明 |
|------|------|
| **真源** | `analysis/features/registry.py`：`BUILTIN_FEATURE_DEFINITIONS`、`feature_manifest_hash(definitions)`（规范化 JSON → SHA256 hex，**64 字符**）。 |
| **API 快照** | `builtin_feature_registry_dict()`；经 **`POST /agent/invoke`**（`tool=list_feature_definitions`）或实现内 `_tool_list_feature_definitions` 返回同一 **`feature_manifest_hash`**。 |
| **创建回测** | `POST /v1/backtests` 请求体 **`feature_manifest_hash`**（8～256 字符，内置为 **64 hex**）须与策略侧锁定的特征集合一致；服务端 `Storage.strategy_get` 命中后 `backtest_insert` + `run_backtest_placeholder`。 |
| **占位内核.metrics** | `analysis/backtest/placeholder_kernel` 写入 **`feature_manifest_builtin_hash`**、**`feature_manifest_matches_builtin`**、**`feature_manifest_builtin_count`**（观测用，非硬门禁；自定义 manifest 时 `matches_builtin=false`）。 |
| **回归** | `test_feature_registry_t045.py`；`test_api_server.py::test_v1_backtests_builtin_feature_manifest_hash_aligns_with_registry`；`test_backtest_t041.py::test_synthetic_metrics_builtin_hash_matches`。 |

## Risk（横切 · INTENT / 规则）

| 路径 | 职责 |
|------|------|
| `risk/intent/intent_fsm.py` | INTENT 状态机 |
| `risk/rules/policy.py` | `execution_mode`、`live_trading_allowed()` |
| `risk/validators/guards.py` | `intent_allows_live_submit` |
| `risk/limits/` | 占位 |

## Execution（可选 · US-4 · M-EXE）

| 路径 | 职责 |
|------|------|
| `execution/connectors/adapter.py` | `ExecutionAdapter` Protocol |
| `execution/connectors/dry_run_adapter.py` | `DryRunExecutionAdapter`（纸面/预检，无交易所） |
| `execution/__init__.py` | 对外 re-export（含 risk 侧 INTENT/门禁） |

设计说明：[EXECUTION-LAYER-DESIGN.md](EXECUTION-LAYER-DESIGN.md)。

## Foundation（配置与偏好）

| 路径 | 职责 |
|------|------|
| `foundation/config.py` | 环境配置 |
| `foundation/i18n.py` | 文案 |
| `foundation/subscriber_prefs.py` | 用户偏好 |

## HTTP 门面（过渡）

| 路径 | 职责 |
|------|------|
| `api/` | 只读 HTTP API、Web 控制台 |

## Payments / Support

| 路径 | 职责 |
|------|------|
| `payments/` | 充值监听、OKX 客户端 |
| `support/app_background.py` | 异步任务生命周期 |

## Harness（ verification · runtime · 场景库）

| 路径 | 职责 |
|------|------|
| `harness/verification/assurance.py` | P3.5：**`HARNESS_TRACE_KINDS`**、**`normalize_harness_trace_kind()`**（`Storage.harness_trace_insert` 复用）；落库见 `intelligence/storage` |
| `harness/verification/replay_payload.py` | 盒 3：`replay`/`simulation` **payload** 建议键与顶层字段归并；可选 **`SIGNALX_HARNESS_REQUIRE_INPUT_REF`** 强校验 `input_ref` |
| `harness/runtime/agent/` | LLM 简报、会话、投研 / Platform Agent、`openai_tool_loop` |
| `harness/assurance/scenarios/` | Assurance 示例夹具与说明（`input_ref` 可指向此目录下 JSON） |

## 契约与网关（仓库根 · 非 hatchling 顶层包）

| 路径 | 职责 |
|------|------|
| **[`contracts/README.md`](../../contracts/README.md)** | OpenAPI 索引、`schemas/openapi-ts.yaml`、双份镜像校验、**002 出站 Webhook** 契约说明与 **TS 类型**入口 |
| **`services/api-ts/`** | TS 网关（透传 Python `/v1/*`）；**`@alphaengine/api-gateway/webhook-outbound`** 与 OpenAPI `WebhookOutboundPayload` / `Webhook*` 对齐 |

叙事挂载：**[ARCHITECTURE.md](ARCHITECTURE.md) §9**。

## 入口

| 路径 | 职责 |
|------|------|
| `core/cli.py` | Bot + 调度（`core.intelligence.ingestion.scheduler`） |
| `core/api/api_main.py` | **`main`**：`uvicorn` 进程入口（`alphaengine-api` / `signalx-api`） |
| `core/api/api_server.py` | **`create_app`**：FastAPI 工厂；`include_router` + 鉴权依赖 + 异常处理 + 注册中间件 |
| `core/api/api_lifespan.py` | **`lifespan`**：`Storage` 初始化、限流后端 |
| `core/api/api_middleware.py` | **`register_v1_schema_headers`**：`/v1/*`、`/agent/*` 响应头 |
| `core/api/api_auth.py` | **`_auth_and_limit`** 等：API Key 与 per-key / per-IP 限流 |
| `core/api/api_env.py` | **`api_docs_enabled`**（`SIGNALX_API_DOCS`） |
| `core/api/unified_signals.py` | PRD §5 统一信号视图（列表/单条 ULID；供 **feed** 与 **Agent 工具** 共用） |
| `core/api/platform_agent_tools.py` | **`platform_tool_dispatch`**、`search_signals` 等 stub/chat 工具 |
| `core/api/strategy_backtest_api.py` | 策略行映射、**`BacktestCreateBody`**、回测创建 envelope（路由与 Agent 共用） |
| `core/api/agent_invoke_handlers.py` | **`AgentInvokeBody`**、chat/stub 分支、Agent 日配额 |
| `core/api/health_payload.py` | **`health_pipeline_round_snapshot`** 等（`/health` 摘要截断） |
| `core/api/v1_envelope.py` | **`v1_item` / `v1_items` / `API_SCHEMA_VERSION`**（路由与子模块共用） |
| `core/api/harness_verification_api.py` | H-2：**`HarnessVerificationTraceCreateBody`**、`harness_trace_row_to_item` |
| `core/api/execution_intent_api.py` | T-060：`ExecutionIntentCreateBody` / `Transition`、`intent_row_to_api_item`、**H-1** / dry-run 钩子 |
| `core/api/routers/harness_verification.py` | **`APIRouter`**：`/v1/harness/verification-traces` |
| `core/api/routers/execution_intents.py` | **`APIRouter`**：`/v1/execution/intents*` |
| `core/api/routers/signals_feed.py` | **`APIRouter`**：`/v1/announcements` … **`/v1/signals*`** |
| `core/api/routers/strategies_backtests.py` | **`APIRouter`**：`/v1/strategies*`、`/v1/backtests*` |
| `core/api/routers/agent_invoke.py` | **`APIRouter`**：`POST /agent/invoke` |
| `core/api/routers/health.py` | **`APIRouter`**：`GET /health`（无 Key） |
| `apps/cli/__main__.py` | `python -m apps.cli` → `core.cli` |

---

**导入约定**：跨层使用 `from core.intelligence.*`、`from core.analysis.*`、`from core.foundation.*`、`from core.execution.*`、`from harness.runtime.agent.*`、**`from harness.verification.*`**（H-2 留痕与 payload 归一）。请勿再引用已删除的 `src/signalx`、`signalx.*` 或已移除的 **`core.harness`**。
