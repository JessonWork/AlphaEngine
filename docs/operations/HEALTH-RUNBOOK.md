# /health 可观测与告警 Runbook（G-04）

> **迭代计划**：[`docs/product/ITERATION-PLAN.md`](../product/ITERATION-PLAN.md) §6 **G-04**。

## 探活层级

| 端点 | 含义 |
|------|------|
| **TS `GET /health`**（默认 `:3000`） | **`gateway_ok`**：网关已响应；**`ok`**：全栈（已拉到 Python `/health` 且上游健康）；**`python_health`**：上游 JSON 全文。 |
| **Python `GET /health`**（默认 `:8787`） | **`db_ok`**、**`source_health`**、**`pipeline_exchange_round`**、**`pipeline_chain_round`** 等；无 `python_health` 包装。 |

**建议**：面向用户或 LB 探活用 **TS `/health`**；仅 Python 进程时用 **8787**（与 `scripts/health-check.sh` 一致）。

## 快速人工排障

一键（本仓脚本，需本地 `curl` + `python3`）：

```bash
./scripts/health-check.sh          # Python :8787 /health
./scripts/health-check.sh ts         # TS :3000 /health（`SIGNALX_TS_URL`）
./scripts/health-check.sh all        # 依次两者
```

与 **`verify-us1.sh` 联跑**（API+TS 已起、`.env` 已配 Key 时）：  
- `VERIFY_US1_RUN_HEALTH_CHECK_ALL=1 ./scripts/verify-us1.sh` — 末尾再执行 **health-check all**（`SIGNALX_PYTHON_API_BASE` / `SIGNALX_TS_URL` 与烟测一致）。  
- `VERIFY_US1_RUN_PROM_EXPORT=1 ./scripts/verify-us1.sh` — 末尾用 **TS `GET /health`** 跑一次 **`python3 -m scripts.health_export_prom_metrics --stdin`**，并校验导出含 `alphaengine_health_ts_stack_ok` / `alphaengine_health_python_db_ok`（**G-04**；须 **python3**、仓根为 `PYTHONPATH`）。可与上一开关 **叠加**。  
- `VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST=1 ./scripts/verify-us1.sh` — 经 TS **GET `/v1/strategies`**、**GET `/v1/backtests`**（**F-04**；与烟测相同 **`X-API-Key: $SIGNALX_API_KEY`**）。  
- `VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1 ./scripts/verify-us1.sh` — 经 TS **GET `/v1/execution/intents`**（**F-05**；与烟测相同 **`X-API-Key: $SIGNALX_API_KEY`**）。

**测试策略（分层）**：单元测覆盖导出逻辑与告警示例 — `pytest tests/unit/test_health_export_prom_metrics.py` **`test_m1_ci_docs_contract.py`** **`test_verify_us1_contract.py`**；集成烟测在本地起双进程后按需设上述环境变量。

```bash
# TS（合并后）
curl -sS http://127.0.0.1:3000/health | jq '{gateway_ok,ok,python_reachable,python_health_error,py_db:.python_health.db_ok,ex:.python_health.pipeline_exchange_round,ch:.python_health.pipeline_chain_round}'

# Python 直连
curl -sS http://127.0.0.1:8787/health | jq '{ok,db_ok,ex:.pipeline_exchange_round,ch:.pipeline_chain_round}'
```

| 现象 | 可能原因 | 动作 |
|------|----------|------|
| **`gateway_ok` true、`ok` false** | Python 未起、不可达、DB 失败、上游 `ok: false` | 查 `python_health_error`；起 `alphaengine-api`；查 PG **`DATABASE_URL`**；读 **`python_health.last_error`**（若有） |
| **`gateway_ok` 无或请求失败** | TS 网关未监听 | 起 `services/api-ts`；查端口与防火墙 |
| **`db_ok` false** | PG 不可连或迁移异常 | 日志中 **`API storage: PostgreSQL host=…`**；`psql`/云厂商控制台 |
| **管道轮次长期 null** | 调度/Bot 未跑 ingest | 确认 `run_pipeline` / `run_chain_pipeline` 在跑；看 `source_health` |

## Prometheus 指标（G-04 落地）

将 TS **`GET /health`** 合并 JSON 转为 **`alphaengine_health_*` gauge**（供 node_exporter textfile 或管道使用）：

- 脚本：`scripts/health_export_prom_metrics.py`（`ALPHAENGINE_HEALTH_URL`）
- 说明与 cron 示例：`docs/operations/alerting/README.md`
- 告警规则样例：`docs/operations/alerting/prometheus-health-alerts.example.yml`
- 单测：`pytest tests/unit/test_health_export_prom_metrics.py`

## 告警规则（示例，择一落地）

以下为 **阈值思路**；若已用 `alphaengine_health_*` 指标，可直接套用 **alerting** 目录内 YAML。其余 PromQL / 云监控 DSL 按平台改写。

1. **`stack_down`**：`http_probe{url="/health"} == 0` 或 **TS** `ok != 1` 连续 **2～3** 个周期（周期 30s～1min）。  
2. **`gateway_only_up`**：`gateway_ok == 1` 且 **`ok == 0`** 持续 **> 5min** → 判为 **上游故障**（与仅网关存活区分）。  
3. **`db_degraded`**：JSONPath **`python_health.db_ok == false`**（若走 TS）或直接 Python **`db_ok == false`**。  
4. **`ingest_stale`**（可选）：**`python_health.source_health`** 中关键源 **`last_run_at`** 早于当前 **> 2× `scrape_period`**（字段为 ISO/文本，告警前先在查询里 `now() - parsed_ts`）；或 **`consecutive_failures`** ≥ 阈值（如 3）且 **`backoff_until`** 未过期。  
5. **`pipeline_round_stale`**（可选）：**`pipeline_exchange_round.finished_at`** 或 **`pipeline_chain_round.finished_at`** 距当前 **> N 小时**（N 按调度周期×2 取，Bot 未跑时两字段长期不更新）。

### jq / 脚本探针片段（便于抄到 Prometheus blackbox / 自定义 exporter）

```bash
# TS /health：全栈是否 healthy（真则 exit 0）
curl -sf http://127.0.0.1:3000/health | jq -e '.ok == true' >/dev/null

# 仅网关活、上游挂（可用于 alert「gateway_only_up」）
curl -sf http://127.0.0.1:3000/health | jq -e '.gateway_ok == true and .ok == false' >/dev/null && echo ALERT_upstream_down

# 上游 DB（经 TS 包装）
curl -sf http://127.0.0.1:3000/health | jq -e '.python_health.db_ok == false' >/dev/null && echo ALERT_db
```

## 演练

- **Staging**：人为停 Python API，确认告警命中 **`ok: false`**；恢复后告警恢复。  
- 记录：**日期、操作人、告警渠道、误报原因**（若有）。**分步模板 + 样例**：[`STAGING-DRILL-TEMPLATE.md`](STAGING-DRILL-TEMPLATE.md)。
- **发版合规勾选**（与探活无关但同属发版门禁）：[`CONSTITUTION-REVIEW-CHECKLIST.md`](CONSTITUTION-REVIEW-CHECKLIST.md) **G-01**。

**版本**：1.6 · 2026-04（`VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST`、**`VERIFY_US1_RUN_EXECUTION_INTENTS_LIST`**；见 `FEATURE-MANIFEST-BACKTEST-PATH.md`）
