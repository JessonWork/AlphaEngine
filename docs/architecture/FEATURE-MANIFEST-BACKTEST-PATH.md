# 特征 manifest → 回测路径（M2 / P4 盒 2）

> **用途**：用一页 **可审计叙述** 固定「线上一致特征版本 → 回测请求体」关系，避免口头漂移；与 [`ITERATION-PLAN.md`](../product/ITERATION-PLAN.md) 盒 2、[`PRD-AlphaEngine.md`](../product/PRD-AlphaEngine.md) §5 及 **OpenAPI `BacktestCreateRequest` / `BacktestMetrics`** 对齐。

## 路径（Release 速查）

| 步 | 做什么 | 代码 / 契约锚点 |
|----|--------|-----------------|
| 1 | **内置特征表** → 稳定 **manifest 哈希** | `core/analysis/features/registry.py` · **`builtin_feature_registry_dict()`** → `feature_manifest_hash`（64 hex） |
| 2 | **POST `/v1/backtests`** 的 `feature_manifest_hash` 必须与步骤 1 **一致**（若声明跑在内置表上） | `core/api/api_server.py` · `BacktestCreateBody`；**观测**：`BacktestMetrics.feature_manifest_matches_builtin`、`feature_manifest_builtin_hash` |
| 3 | 回测内核读策略 **entry/exit**（`jsonlogic` 沙箱） | `core/analysis/backtest/placeholder_kernel.py`；策略行来自 **`strategies`** |
| 4 | 自动化证据 | **`tests/unit/test_api_server.py::test_v1_backtests_builtin_feature_manifest_hash_aligns_with_registry`** · **`tests/unit/test_feature_registry_t045.py`** |

## 与 Agent / Web 的关系

- **Agent** `submit_backtest` 与 **POST `/v1/backtests`** 同一信封（须同一 `feature_manifest_hash` 长度与策略存在性）。
- **Web**「策略 / 回测」页签只读列表；提交回测仍走 **Agent 面板** 或 HTTP POST。

## 烟测（可选）

双进程已起、`.env` 已设 `SIGNALX_API_KEY`：

```bash
VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST=1 ./scripts/verify-us1.sh
```

与 [`HEALTH-RUNBOOK.md`](../operations/HEALTH-RUNBOOK.md) 中其它 `VERIFY_US1_*` 开关可叠加（例如 **F-05** 执行 INTENT 列表：`VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1 ./scripts/verify-us1.sh` — **`GET /v1/execution/intents`**）。

**版本**：1.1 · 2026-04（烟测与 F-05 交叉引用）
