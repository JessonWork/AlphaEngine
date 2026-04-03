# Data Model — 001-alphaflow-platform

> **说明**：逻辑实体与字段需求级定义；生产物理表以 **PostgreSQL** 为准；**SQLite** 仅单测或迁移。**单一事实来源（字段级）**： [PRD-AlphaEngine.md §5](../../docs/product/PRD-AlphaEngine.md) 与 OpenAPI `UnifiedSignalItem`。  
> **架构挂载**：实体与 **M-\*** 对应关系见 [ARCHITECTURE.md §10](../../docs/architecture/ARCHITECTURE.md)；**横切契约**（`schema_version`、`feature_manifest_hash`、INTENT、验证记录类型与 H-2）见该文档 [§9](../../docs/architecture/ARCHITECTURE.md)。

## 1. 核心实体

### 1.1 Signal（对外主实体）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| signal_id | ULID/string | ✓ | 全局唯一 |
| schema_version | int | ✓ | 契约版本 |
| type | enum | ✓ | Momentum/Flow/Event/SmartMoney/Risk |
| asset_id / symbol | string | ✓ | 与 dim_asset 对齐 |
| direction | enum | ✓ | long/short/neutral |
| confidence | float | ✓ | [0,1]，校准策略文档化 |
| horizon | string | | 如 `24h` |
| risk_level | enum | | low/medium/high |
| features | array | ✓ | `{name, version, value}[]` |
| evidence | array | ✓ | URL、tx、batch_id |
| valid_from / valid_to | timestamptz | | 可选 |
| provenance | jsonb | ✓ | 规则集 id / 模型版本 |

### 1.2 FeatureDefinition

| 字段 | 说明 |
|------|------|
| feature_id | 稳定标识 |
| version | semver 或 int |
| sql_or_module_ref | 实现引用 |
| deps | 上游特征/原始表 |

### 1.3 Strategy

| 字段 | 说明 |
|------|------|
| strategy_id | |
| version | |
| status | draft/active/archived |
| entry_expr / exit_expr | 沙箱可执行形式 |
| position_size | 小数或公式 |
| owner_user_id | |

### 1.4 BacktestRun

| 字段 | 说明 |
|------|------|
| run_id | |
| strategy_id + version | |
| feature_manifest_hash | 锁定特征集 |
| metrics | ROI, sharpe, max_dd, win_rate JSON |
| status | queued/running/succeeded/failed |

### 1.5 ExecutionIntent（可选）

| 字段 | 说明 |
|------|------|
| intent_id | 行 ID（API `item.intent_id`） |
| user_id | 租户/用户标识 |
| exchange | 交易所代码 |
| symbol | 品种 |
| side / quantity | `buy` \| `sell` + 数量字符串 |
| state | `draft` → `pending_confirm` → `confirmed`，或 `cancelled` / `rejected` |
| risk_checks_passed | string[]（JSON 存 `risk_checks_json`） |
| confirmed_at | 半自动确认时间（UTC） |

**持久化**：表 `execution_intents`（见 `Storage.init_signals_db`，PG/SQLite 双后端）；由 **`alphaengine-api`** 进程初始化（兼容别名 `signalx-api`）。

### 1.6 DimAsset / DimChain

标准主数据：链 ID、符号、精度、合约地址。

### 1.7 RawIngestBatch（逻辑 · FR-D2/D3）

| 字段 | 说明 |
|------|------|
| batch_id | 幂等键（数据源 + 时间窗口或游标） |
| source | scraper/fetcher 标识 |
| started_at / finished_at | |
| row_count | |
| status | success / partial / failed |
| error_summary | 可观测聚合，无堆栈明文 |

采集实现须 **可重试**：同一 `batch_id` 重放不产生重复结构化行（或依赖下游 upsert 键）。

**与现有代码衔接（实现约定，非单独表）**

- **Scrapers**（如 `core/intelligence/ingestion/scrapers/binance.py`、`…/bitget.py`）：一轮调度视为一次逻辑 batch；`source` 建议 `scraper:<模块名>`（例 `scraper:binance`）。`batch_id` 可用 `"{source}:{catalog_or_url_hash}:{run_window_utc}"` 或 **公告 URL** 作为结构化入库的自然幂等键（当前 `Storage.save_announcement` 依赖 URL 去重）。
- **Fetchers**（如 `core/intelligence/ingestion/fetchers/okx_market.py`）：无状态 HTTP；幂等体现在 **只读** 调用与调用方不重复计费，可不落 RawIngestBatch；若以后批式同步链上/行情，再引入 `source=fetcher:<名>` 与 `batch_id=时间桶`。
- **失败观测**：调度层（pipeline / scheduler）日志中应带 `source`、`duration_ms`、聚合错误信息；不向终端用户暴露堆栈。**持久化 RawIngestBatch 表** 可在 M-DATA 强化阶段引入（PG），与 `row_count` 对齐 PRD 观测。

## 2. 与现有 AlphaEngine（PostgreSQL 事实表）的关系

- `exchange_announcements`、`scored_signals`、`engine_signals` 等：**映射为** Event/Momentum 等类型的 **证据源或 M-SIG 输入**；须在 `plan.md` 中维护 **字段映射表**（后续迭代补行）。

## 3. 验证规则（摘要）

- `confidence` 越界 → 拒绝持久化。  
- `evidence` 为空 → 不允许标记为对用户 **可执行** 档位（产品规则可配）。

## 4. 与 PRD-AlphaEngine §5（统一数据契约）字段对照

| PRD §5 | 本文件（§1.1 Signal） | 备注 |
|---------|------------------------|------|
| `signal_id` | signal_id | 一致 |
| `schema_version` | schema_version | 一致 |
| `type` | type | 一致 |
| `symbol` / `asset_id` | asset_id / symbol | 一致（双字段名兼容） |
| `direction` | direction | 一致 |
| `confidence` | confidence | 一致 |
| `horizon` | horizon | 一致 |
| `risk_level` | risk_level | 一致 |
| `features` | features | 一致 |
| `evidence` | evidence | 一致 |
| `valid_from` / `valid_to` | valid_from / valid_to | 一致 |
| `provenance` | provenance | 一致 |

**PRD Strategy 提要**：`bindings`（引用 signal 类型或实例）— 本文件 §1.3 以 `entry_expr` / `exit_expr` 表达逻辑；**bindings** 可在实现层为 JSON 字段或 strategy 版本边表，正式加列时同步 PRD 与 OpenAPI。

**PRD Execution INTENT**：与本文件 §1.5 一致（`intent_id`、`user_id`、`exchange`、`side`、`qty`、`risk_checks_passed`、`state`）。
