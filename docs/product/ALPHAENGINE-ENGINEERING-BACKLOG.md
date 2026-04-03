# AlphaEngine — 工程拆解（后端 / API / 数据）

> **用途**：把 [PRD-AlphaEngine.md](PRD-AlphaEngine.md) 落到 **可排期任务**；优先级遵循 [PRODUCT-ITERATION.md](../architecture/PRODUCT-ITERATION.md)（先做网关与用户面，再加深 Python 与存储）。  
> **说明**：以下为 **AlphaEngine 产品** 的能力拆解（单产品线）；首周/首月可只勾选「启动包」。任务须能挂载到 [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) 的 **层/链/Harness**；涉及 **可成交执行** 的须对照 **§11（H-1/H-2）** 与 [PRODUCT-ITERATION.md](../architecture/PRODUCT-ITERATION.md) **P3.5 / P-8**。

---

## 0. 契约与版本

- **对外 REST/GraphQL**：由 `services/api-ts` 暴露；版本前缀 `/v1`（与现有 Python 只读 API 并存期可走代理）。  
- **内部**：Python 以本仓 **`core.*` / `harness.*`** 为主；HTTP + OpenAPI（后期可评估 protobuf）。  
- **Signal / Strategy / INTENT**：字段级需求以 [PRD-AlphaEngine.md §5](PRD-AlphaEngine.md) 与 [data-model.md](../../.specify/specs/001-alphaflow-platform/data-model.md)、OpenAPI 为真源；`schema_version` **必选**（与当前 Webhook/API 习惯一致）。

---

## 1. 数据层（Data Infrastructure）

### 1.1 逻辑组件

| 任务 ID | 组件 | 交付物 |
|---------|------|--------|
| D-01 | Ingestion 框架 | 可插拔 Worker（队列 + 重试 + 幂等键） |
| D-02 | Raw 存储 | 对象存储或 PG `raw_events`（blob + source + ts） |
| D-03 | Structured 层 | 规范化表：`transactions`、`wallet_events`、`exchange_ticks`（按源增量建） |
| D-04 | Listing/Delist 管线 | 复用现有 `scrapers` + 解析；输出统一 `structured.listings` |
| D-05 | 链上扩展 | EVM 索引或第三方供应商抽象；Solana/BTC 单独里程碑 |
| D-06 | Feature 注册 | 表 `feature_definitions`（name、版本、sql/代码路径、owner） |

### 1.2 建议表（首版 PostgreSQL，可与 SQLite 迁移计划并列）

| 表 | 用途 |
|----|------|
| `raw_ingest_log` | 数据源、批次、checksum |
| `dim_chain`、`dim_asset` | 链与资产主数据 |
| `fct_wallet_flow` | 聚合后的资金流（示例） |
| `feature_values` | (entity_id, feature_id, ts, value) 或按 ClickHouse 后期迁移 |

---

## 2. Signal Engine（Python）

| 任务 ID | 内容 | 交付物 |
|---------|------|--------|
| S-01 | **信号本体** | 表/API：`signals`（symbol、direction、confidence、features[]、horizon、risk_level、type、schema_version） |
| S-02 | 规则层 P0 | Rule-based 生成器注册表；配置 YAML/JSON |
| S-03 | 与现有 Engine 对齐 | `engine_signals` / `scored_signals` 与 PRD Signal 的 **映射文档 + 迁移脚本** |
| S-04 | 类型枚举 | Momentum / Flow / Event / SmartMoney / Risk；与事件源字段可追溯 |

---

## 3. Strategy Engine（Python）

| 任务 ID | 内容 | 交付物 |
|---------|------|--------|
| ST-01 | 策略定义存储 | `strategies`（name、version、entry_expr、exit_expr、position_size、owner） |
| ST-02 | 沙箱执行器 | 安全表达式或受限 DSL（禁止任意 OS 调用） |
| ST-03 | 与 Signal 组合 | 多信号加权/投票；单元测试 |

---

## 4. Backtest Engine（Python）

| 任务 ID | 内容 | 交付物 |
|---------|------|--------|
| B-01 | 回测内核 | 时间推进、滑点与费率参数可配置 |
| B-02 | 指标 | ROI、Sharpe、Max DD、Win Rate；与单次运行 `backtest_runs` 表 |
| B-03 | 与 Feature 一致 | **同一特征构建代码路径** 生成回测输入（防线上线下不一致） |

---

## 5. Execution Engine（独立边界）

| 任务 ID | 内容 | 交付物 |
|---------|------|--------|
| E-01 | API 密钥模型 | 用户加密存储、轮换、审计日志 |
| E-02 | 下单路由 | Binance/OKX 适配器接口；**仅用户密钥** |
| E-03 | 风控服务 | 最大仓位、单日限额、止损单；与策略输出解耦 |
| E-04 | 半自动门 | 「用户确认」状态机；事件表 `execution_intents` |

---

## 6. Agent（TypeScript + Python tools）

| 任务 ID | 内容 | 交付物 |
|---------|------|--------|
| A-01 | Router | 意图分类 → 工具调用列表 |
| A-02 | Tool：`search_signals`、`get_features`、`run_backtest`（async job） | HTTP 调 Python |
| A-03 | 配额与计费 | 与 `plan` / Institution 对齐 |

---

## 7. API（TypeScript）

| 端点（示例） | 说明 |
|--------------|------|
| `GET /v1/signals` | 分页、筛选 type/chain/confidence |
| `GET /v1/signals/:id` | 详情 + 证据引用 |
| `POST /v1/strategies` | 创建策略（Pro） |
| `POST /v1/backtests` | 提交任务，返回 `job_id` |
| `GET /v1/backtests/:id` | 状态与指标 |
| `POST /v1/execution/intents` | 半自动：创建待确认单 |
| `POST /agent/invoke` | Agent 入口（鉴权） |

---

## 8. 前端（Web）

| 任务 ID | 页面 | 依赖 API |
|---------|------|----------|
| F-01 | 机会流 | `GET /v1/signals` |
| F-02 | 币种详情 | Signal + Feature 时间序列 |
| F-03 | AI 对话 | `/agent/invoke` |
| F-04 | 策略列表与回测 | Strategy + Backtest API |
| F-05 | 交易 / 风控视图 | Execution intents + 仓位（只读先行） |

---

## 9. 首周「启动开发」最小集合（建议）

若目标是一周内 **团队全员可写代码**，建议只锁定：

1. **D-01 + D-04**：沿用现仓采集，产出结构化 listing 事件入库（PG 或暂 SQLite + 导出）。  
2. **S-01 + S-03**：定稿 `signals` 表与 JSON 与现有 `engine_signals` 映射。  
3. **api-ts**：`GET /v1/signals` **读** 新表或聚合视图（可先 mock）。  
4. **apps/web**：单列 **机会流** 只读页，只调 TS。  

Backtest / Strategy / Execution **不接**，避免首周范围爆炸。

---

## 10. 相关文档

- [ARCHITECTURE.md](../architecture/ARCHITECTURE.md)  
- [PRD-AlphaEngine.md](PRD-AlphaEngine.md)
