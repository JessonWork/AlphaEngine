# Staging 演练记录模板（G-04）

> 与 [`HEALTH-RUNBOOK.md`](HEALTH-RUNBOOK.md)、`ITERATION-PLAN.md` §6 **G-04**、[`M1-CHECKLIST.md`](M1-CHECKLIST.md) 对齐；每次演练填**一张记录表**，附命令输出或监控截图链接。

## 推荐演练步骤（可照抄）

1. **基线**：在 Staging 执行  
   `curl -sS "https://<ts-host>/health" | jq '{gateway_ok,ok,db:.python_health.db_ok}'`  
   确认 **`ok`** 与 **`gateway_ok`** 与预期一致。
2. **注入**：**择一** — 停 Python API、模拟 PG 不可达、或阻断 TS→Python 网络。
3. **观察**：约 1～3 个探针周期内，期望告警 **`stack_down`** 或 **`gateway_only_up`**（见 Runbook）触发。
4. **恢复**：撤回故障注入，确认 **`ok`** 恢复且告警 **auto-resolve**（或手动关闭并记原因）。
5. **填表**：下方记录表 + 附 `curl` 输出片段或告警平台截图 URL。

| 字段 | 填写 |
|------|------|
| **日期 / 时区** | |
| **环境** | staging / preprod |
| **操作人** | |
| **探针** | TS `GET /health` → `ok` / `gateway_ok` / `python_health.db_ok` / 管道轮次 |
| **告警** | 是否故意注入故障；告警是否在约定窗口内触发与恢复 |
| **结论** | pass / fail；fail 时根因与跟踪单号 |
| **备注** | 误报、阈值调整建议 |

### 附录 · 样例记录（虚构，填表时请替换）

| 日期 | 环境 | 操作人 | 注入 | 结论 |
|------|------|--------|------|------|
| 2026-04-02 UTC | staging | alice | 停 `alphaengine-api` 90s | **pass**：2min 内 `ok=false` 告警触发，恢复后 1min 内恢复 |

**版本**：1.1 · 2026-04（步骤化 + 样例行）
