# Contracts — 001-alphaflow-platform

## 对外 API（真源）

- **Primary（OpenAPI 3.0）**：[openapi-ts.yaml](./openapi-ts.yaml) — 当前 **`info.version`: 0.1.10**。路径包含：`GET /health`（TS 探测 Python；**`HealthGatewayTs`**：`gateway_ok`、`python_health`）、`GET/POST /v1/*`（含 signals 单条、execution intents、backtests）、`POST /agent/invoke`（`search_signals`、`list_feature_definitions`、**`submit_backtest`**；TS 透传 Python）。
- **Python ↔ TS 对齐**：[python-v1-alignment.md](./python-v1-alignment.md) — 路径、查询参数、鉴权、响应头。
- **运行态真源**：Python `core/api/api_server.py`；TS `services/api-ts/src/index.ts`。变更路由时须 **同步** OpenAPI 与本表（根目录 `contracts/schemas/` 可作为副本；以本包与实现对齐为准）。
- **架构约束**：对外路径的分层（TS 网关 → Python）、**B 链** Agent 与 **C 链** Execution 边界见 [ARCHITECTURE.md](../../../docs/architecture/ARCHITECTURE.md) §5、§9、§10。

## 内部 RPC / Worker（占位）

- Python Agent 工具：`POST /agent/invoke`（`search_signals`）；更多 tools 见 `tasks.md` US-5 后续项  
- 回测 Job：`POST /internal/backtests`（可选，仅内网）

## 版本策略

- URL：`/v1/...`  
- JSON 根级：`schema_version`（与现有仓库约定一致）

## 维护

| 变更类型 | 动作 |
|----------|------|
| 向后兼容扩展字段 | Minor bump 文档 + 通知 |
| 破坏性字段 | `schema_version` 递增 + 迁移说明 |
