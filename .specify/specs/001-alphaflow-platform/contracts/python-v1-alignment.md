# Python `/v1/*` ↔ TypeScript 网关对齐表

> **Python 真源**：`core/api/api_server.py`  
> **TS 网关**：`services/api-ts/src/index.ts` — `GET` / `POST /v1/*` 与 **`POST /agent/invoke`** 将 **path + query**（及 POST JSON body）转发至 `SIGNALX_PYTHON_API_BASE`，并转发 `Authorization`、`X-API-Key`。

## 路径与方法

| 方法 | 路径 | Python 函数 | TS 代理 |
|------|------|----------------|---------|
| GET | `/health` | `health()` | **否**（TS **探测并合并** Python `/health`：`gateway_ok`、`ok`、`python_health` 等，见下表） |
| GET | `/v1/announcements` | `list_announcements` | 是 |
| GET | `/v1/exchange_signals` | `list_exchange_signals` | 是 |
| GET | `/v1/chain_signals` | `list_chain_signals` | 是 |
| GET | `/v1/scored_signals` | `list_scored_signals` | 是 |
| GET | `/v1/engine_signals` | `list_engine_signals` | 是 |
| GET | `/v1/signals` | `list_unified_signals` | 是 |
| GET | `/v1/signals/{source}/{row_id}` | `get_unified_signal`（`source`= scored\|engine） | 是 |
| GET | `/v1/strategies` | `list_strategies` | 是 |
| GET | `/v1/strategies/{strategy_id}` | `get_strategy` | 是 |
| GET | `/v1/backtests` | `list_backtests` | 是 |
| POST | `/v1/backtests` | `create_backtest` | 是 |
| GET | `/v1/backtests/{run_id}` | `get_backtest` | 是 |
| POST | `/agent/invoke` | `agent_invoke` | 是 |
| POST | `/v1/execution/intents` | `create_execution_intent` | 是 |
| GET | `/v1/execution/intents` | `list_execution_intents` | 是 |
| GET | `/v1/execution/intents/{intent_id}` | `get_execution_intent` | 是 |
| POST | `/v1/execution/intents/{intent_id}/transition` | `transition_execution_intent` | 是 |
| POST | `/v1/harness/verification-traces` | `create_harness_verification_trace`（P3.5 · **H-2**） | 是 |
| GET | `/v1/harness/verification-traces` | `list_harness_verification_traces` | 是 |
| GET | `/v1/harness/verification-traces/{trace_id}` | `get_harness_verification_trace` | 是 |

> 未来若 Python 增加新 `GET /v1/...`，须在 **本轮 OpenAPI** 与 **本表** 增补一行（`openapi-ts.yaml` 当前枚举上述六类稳定只读 `GET`（含聚合 `/v1/signals`）；网关对其它子路径仍可转发，但 **契约以文档列出者为稳定对外面**）。

## TS `GET /health`（网关自有，合并上游）

| 字段 | 说明 |
|------|------|
| `gateway_ok` | 恒 `true`：表示 **TS 进程**已生成 JSON（与 **全栈** `ok` 区分；仅网关起、Python 未起时 `ok` 为 `false`）。 |
| `ok` | **全栈**：上游可达、HTTP 2xx、JSON 为对象、且 **`python_health.ok !== false`**。 |
| `python_reachable` | 是否收到 Python HTTP 响应（含 4xx/5xx）。 |
| `python_health_error` | 连接/超时/非 JSON/上游非 2xx 等（可选）。 |
| `python_health` | 上游 **`SIGNALX_PYTHON_API_BASE/health`** 的完整 JSON（可选；成功解析 2xx 体时存在），含 `db_ok`、`source_health`、`pipeline_exchange_round`、`pipeline_chain_round` 等。 |

契约：**`components.schemas.HealthGatewayTs`**（`openapi-ts.yaml` **0.1.10+**）。

## 鉴权与响应头

| 项 | Python | TS |
|----|--------|-----|
| API Key | `Authorization: Bearer <token>` 或 `X-API-Key` | 原样转发 |
| 成功响应 `schema_version` | 响应体根级 `schema_version`（列表/单条包裹内均为 API 层版本） | 透传 |
| 响应头 | `/v1/*` 与 `/agent/*` 带 `X-AlphaEngine-Api-Version`、`X-AlphaEngine-Schema-Version` | 透传 Python 响应头 |

## `UnifiedSignalItem`（PRD-AlphaEngine §5 映射摘要）

列表/详情 **`GET /v1/signals`**、**`GET /v1/signals/{source}/{row_id}`** 的 `items[]` / `item` 形态以 OpenAPI **`components.schemas.UnifiedSignalItem`** 为准。与产品契约对齐要点：

| 字段 | 说明 |
|------|------|
| `signal_id` | ULID（`public_signal_id`）；`GET /v1/signals?signal_id=` 同参 |
| `contract_schema_version` | 信号契约版本（PRD §5 `schema_version`） |
| `valid_from` / `valid_to` | ISO8601；`listing_flow` 默认 `valid_to` = `valid_from` + 24h；`listing_event` 多为 `valid_to`: null |

完整字段与必填集见根目录 **`contracts/schemas/openapi-ts.yaml`**（与 `.specify/.../contracts/` 镜像同步）。

## 查询参数（摘要）

| 路径 | 参数 |
|------|------|
| `/v1/announcements` | `after_id`, `limit`, `url`（单条） |
| `/v1/exchange_signals` | `after_id`, `limit`, `announcement_id` |
| `/v1/chain_signals` | `after_id`, `limit`, `scored_signal_id`，**`signal_id`**（发射行 ULID，与 `scored_signal_id` 互斥） |
| `/v1/scored_signals` | `after_id`, `limit`, `scored_signal_id`, `chain`+`token_address`（或 `address`） |
| `/v1/engine_signals` | `after_id`, `limit`, `engine_signal_id` |
| `/v1/signals` | `limit`, `feed`(all\|chain\|exchange), `chain`（可选）；**`signal_id`**（ULID，可选，命中则返回 **`item`** 单条 envelope） |
| `/v1/signals/{source}/{row_id}` | `source`= `scored`（`scored_signals.id`）或 `engine`（`engine_signals.id`） |
| `POST /v1/backtests` | JSON：`strategy_id`, `strategy_version`, `feature_manifest_hash`（8～256 字符） |
| `GET /v1/backtests/{run_id}` | 路径参数 `run_id` |
| `POST /agent/invoke` | JSON：`tool`（`search_signals` \| `list_feature_definitions` \| `submit_backtest`）、`arguments`（`search_signals` 可含 **`signal_id`**（ULID），与 `GET /v1/signals?signal_id=` 同源；`submit_backtest` 同 `POST /v1/backtests`）、`messages`（预留） |
| `POST /v1/execution/intents` | JSON：`user_id`、`exchange`、`symbol`、`side`（buy\|sell）、`quantity`、`risk_checks_passed`（可选） |
| `POST /v1/execution/intents/{id}/transition` | JSON：`action` = `submit_for_confirm` \| `confirm` \| `cancel` \| `reject` |
| `POST /v1/harness/verification-traces` | JSON：`trace_kind`（`replay` \| `simulation` \| `risk_check`）、`feature_manifest_hash`、`strategy_id`、`strategy_version`（可选）、`intent_id`（可选）、`payload`（可选对象） |
| `GET /v1/harness/verification-traces` | `intent_id`（可选）、`limit` |
| `GET /v1/harness/verification-traces/{trace_id}` | 路径参数 |

成功回测时 `item.metrics.kernel`：`okx_strategy_v1`（OKX 公开 K 线 + 策略 DSL）或 `placeholder_synthetic_v1`（`SIGNALX_BACKTEST_USE_OKX=0` / 网络或 OKX 失败时的合成回退）。字段全集见 OpenAPI `BacktestMetrics`。

详见 OpenAPI：`openapi-ts.yaml` 与 IDE 跳转至 `api_server.py` 中 `Query(...)` 定义。

**版本**：与 `openapi-ts.yaml` 同步维护（含 `UnifiedSignalItem.valid_to`，2026-04）

**Agent 配额**：`SIGNALX_AGENT_DAILY_LIMIT_PER_KEY`（Python 进程环境变量，UTC 日历日，0=关闭）；超限响应 429。详见 `api_server._enforce_agent_turn_quota` / `Storage.agent_try_consume_turn`。
