# 告警与指标（M1 · G-04）

> **前置**：探活语义见 [`HEALTH-RUNBOOK.md`](../HEALTH-RUNBOOK.md) — 本文只写 **如何把 `/health` 变成 Prometheus 可告警的 gauge**。

## 指标导出（推荐：node_exporter textfile）

1. 指向 **TS** 合并端点（与 LB 探活一致）：
   ```bash
   export ALPHAENGINE_HEALTH_URL="https://<ts-host>/health"
   ```
2. 定期执行（cron 或 systemd timer，周期 30s～1min）：
   ```bash
   uv run python scripts/health_export_prom_metrics.py \
     > /var/lib/prometheus/node-exporter/alphaengine_health.prom.$$
   mv /var/lib/prometheus/node-exporter/alphaengine_health.prom.$$ \
      /var/lib/prometheus/node-exporter/alphaengine_health.prom
   ```
   路径须与 **node_exporter** `--collector.textfile.directory` 一致。
3. 指标名前缀：`alphaengine_health_*`（见脚本内 HELP）。

**本地调试**：`curl -sS http://127.0.0.1:3000/health | uv run python scripts/health_export_prom_metrics.py --stdin`

### 测试策略（M1）

| 层级 | 做什么 |
|------|--------|
| **单元** | `pytest tests/unit/test_health_export_prom_metrics.py`（`--stdin` / mock `urlopen`、指标集合、告警示例 YAML 与指标名一致） |
| **契约** | `pytest tests/unit/test_verify_us1_contract.py`（`verify-us1.sh` 中 **`VERIFY_US1_RUN_*`**：`PROM_EXPORT`、`STRATEGY_BACKTEST_LIST`、`EXECUTION_INTENTS_LIST`、`HEALTH_CHECK_ALL` 等，见 [`HEALTH-RUNBOOK.md`](../HEALTH-RUNBOOK.md)） |
| **集成（人工 / CI 外）** | 启动 `alphaengine-api` + `api-ts` 后按需叠加，例如：`VERIFY_US1_RUN_PROM_EXPORT=1 ./scripts/verify-us1.sh`（全文见 [`HEALTH-RUNBOOK.md`](../HEALTH-RUNBOOK.md) **与 verify-us1.sh 联跑**） |

## Prometheus 告警规则

示例规则（按环境改 `for` 与 labels）：[`prometheus-health-alerts.example.yml`](prometheus-health-alerts.example.yml)

## 与演练模板的关系

故障注入与记录表：[`STAGING-DRILL-TEMPLATE.md`](../STAGING-DRILL-TEMPLATE.md)。

**版本**：1.2 · 2026-04（契约表列全量 `VERIFY_US1_RUN_*` 锚点；F-05 见 RUNBOOK）
