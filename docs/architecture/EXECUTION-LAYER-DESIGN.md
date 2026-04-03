# Execution 层设计草案（US-4，T-060 / T-061 / T-062）

> **合规**：PRD §12 披露与用户适当性仍为 **产品发布必跑**；代码侧提供 INTENT 状态机与闸门锁，**不替代**法务结论。  
> **实盘**：默认 `live_trading_allowed()` 为 **False**；仅当 INTENT `confirmed` **且** 未来策略层显式放行时，才允许调用 `ExecutionAdapter.submit(..., dry_run=False)`。

## 1. 交易所适配（T-061）

- **代码真源**：`core/execution/connectors/adapter.py` 内 **`ExecutionAdapter` Protocol** 与 `ExchangeSubmitRequest` / `ExchangeSubmitResult`；INTENT/门禁见 `core/risk/`。  
- **参考实现（无交易所调用）**：`core/execution/connectors/dry_run_adapter.py` · **`DryRunExecutionAdapter`** — `dry_run=True` 时返回合成 `order_id`；供集成测试与未来 Worker **注入**，**不**等同于已开放实盘。  
- **模式与环境变量**：`policy.execution_mode()` 读取 `SIGNALX_EXECUTION_MODE`（`off` | `paper` | `live`，默认 `off`）。**`live_trading_allowed()` 当前主线仍为 `False`**，防止误配环境变量导致真报单。  
- **纸交易 / 沙箱**：实现类须支持 **`dry_run=True`**（仅校验参数与风控、写审计，不调交易所 API）；或读取配置 `*_SANDBOX_URL` / `*_SIMULATED=1`（与现有 OKX 模拟盘思路一致）。  
- **独立进程**：长期目标为 `services/execution-*` 或 Worker，与主 API **进程隔离**；当前仓库 **无** 默认真实交易所适配器。

## 2. 审计与密钥（T-062）

- **审计日志**（每次 `submit` 或 INTENT 状态迁移）：`intent_id`（若已有）、`user_id`、`exchange`、`symbol`、`side`、`qty`、`dry_run`、`result_ok`、`risk_checks[]`、UTC 时间；保留期见产品 SKU。  
- **可选预演日志**：`SIGNALX_INTENT_LOG_DRY_RUN_SUBMIT=1` 时，INTENT 进入 **`confirmed`** 后由 API 打一条 **`DryRunExecutionAdapter.submit(..., dry_run=True)`** 的 **INFO** 日志（不调交易所）。  
- **用户密钥**：默认 **用户自持**；若托管须 **信封加密**（KMS/硬件模块）+ 访问审计；**禁止**明文落盘于共享日志。  
- **半自动**：PRD 要求的 **二次确认** 须在状态机中编码为显式状态（不在本文件展开状态枚举）。

## 3. 关联文档

- [ARCHITECTURE.md](ARCHITECTURE.md) §7  
- `specs/001-alphaflow-platform/tasks.md` T-060～T-062  

**版本**：0.2（2026-04 · `DryRunExecutionAdapter`）
