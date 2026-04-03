# 权限矩阵草案 — 001（摘录 PRD §5）

> **单一事实来源**：产品侧以 [PRD-AlphaEngine.md §6](../../docs/product/PRD-AlphaEngine.md) 为准；下表 **角色 / 能力键** 与权限叙事 **行级对齐**（Free / Pro / Institutional）。本文件为 **工程可实现** 的机读摘录，随 PRD 变更同步。  
> **关联任务**：T-014（本结构）、T-015（观测附录）。

## 1. 角色

| 角色 ID | 名称 |
|---------|------|
| `free` | Free |
| `pro` | Pro |
| `institutional` | Institutional |

## 2. 能力 × 角色（与 PRD 表对齐）

| 能力键 | Free | Pro | Institutional |
|--------|------|-----|---------------|
| `signal_feed` | 延迟/条数限制（实现定配额） | 全量或高优先 | SLA + 高配额（商业待定） |
| `feature_detail` | 部分字段 | 全量 | 全量 + 导出 |
| `strategy_backtest` | 否 | 是 | 是 + 私有化选项（可选 SKU） |
| `execution` | 否 | 是（用户 Key + 半自动） | 同左 + 审计保留期可配置 |
| `agent_advanced_tools` | 低限额 | 高限额 | 合同约定 |

## 3. 安全需求（需求级，非实现）

- 注册：邮箱/钱包等（实现选型见 `plan.md`）。  
- 密钥：用户自持或加密托管；默认 **用户自持 + 半自动确认**（PRD §5）。  
- 会话：登出全部会话；执行类 INTENT **二次验证**。

---

## 附录 A — 用量与订阅观测（FR-C1，T-015）

> 首版为 **日志字段约定**（`logging`/`structlog` 文本），再接入计费管道；事件名可改，变更时同步 `traceability.md`。

| 事件名（建议） | 含义 | 建议字段 | 当前代码线索 |
|----------------|------|----------|----------------|
| `billing.api_request` | 经 TS 的受控 API 调用 | `route`, `user_tier`, `bytes_out`, `http_status` | TS 网关扩展（预留）；Python `/v1/*` 有 **按 Key/IP 限流**（`SIGNALX_API_RATE_LIMIT_*`） |
| `billing.agent_turn` | Agent 一轮（配额计数成功时） | `limit`, `used`, `tool`, `denied` | Python `api_server._enforce_agent_turn_quota` → `INFO … billing.agent_turn limit=… used=… tool=…` |
| `billing.backtest_job` | 回测作业提交/完成 | `run_id`, `strategy_id`, `status`, `kernel`, `wall_ms` | `POST /v1/backtests` 同步执行；指标见 `metrics_json`「`kernel`」 |

导出到 **计费/SIEM** 时建议至少抽：**时间**、**api_key_fp 或 tenant_id**、**route/event**、**数值用量**；堆栈与原始密钥 **禁止** 出库。

**版本**：0.2（与实现字段对齐草案）
