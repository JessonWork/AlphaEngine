# AlphaEngine 全量能力 — 实现状态与后续阶段

> **性质**：回应「愿景中全部功能」的范围管理。**本仓库已实现的条目**见各 Phase ✓；**需独立项目/账号/合规**的条目仅列集成边界，避免在代码中假装已完成。

> **支付/订阅策略（当前决策）**：**暂不实现 Stripe / 法币卡支付**。订阅与付费意图走 **加密货币支付** 路线（具体链、托管收款、对账与 entitlement 同步另立里程碑）；本仓库现阶段仍以 Telegram **`/plan`**（含管理员管控）与本地 `subscribers` 为权益落点，不绑定 Stripe Webhook。展示层已支持 **`/pay`** + 环境变量 `SIGNALX_USDT_DEPOSIT_ADDRESS` / `SIGNALX_USDT_NETWORK` / `SIGNALX_CRYPTO_PAY_PROVIDER`（如 OKX USDT）。**可选**：`SIGNALX_PAYMENT_WATCH=1` + `SIGNALX_ETH_RPC_URL` + 用户 **`/bind_wallet`** → 轮询主网 USDT `Transfer` 至 **0x 充值地址**，达到门槛与确认数后自动 `plan=pro` 并通知（见 `eth_payment_watch.py`）。已实现 **OKX v5 `deposit-history` 轮询**（`okx_client.py` / `okx_payment_watch.py`，配置 `SIGNALX_OKX_DEPOSIT_*`）；与链上监听可并存，建议生产以一路为主。Webhook / 双向审计另立里程碑。

## Phase A — 本仓库已具备或可单机闭环

| 能力 | 状态 | 说明 |
|------|------|------|
| 多交易所事实层 + 去重 | ✓ | `pipeline` + `exchange_announcements` |
| 链上评分 + Gecko | ✓ | `scored_signals`、调度 |
| Telegram 推送 / 过滤 / plan | ✓ | `bot` + `subscriber_prefs` |
| Webhook + `schema_version` / `signal_id` | ✓ | `webhook_delivery` |
| 只读 HTTP API v1 + 游标 + lookup + `schema_version` | ✓ | `api_server` |
| 密钥 / IP 限流（进程内） | ✓ | `api_rate_limit`、中间件 |
| LLM 简报（表达层）+ URL 校验 | ✓ | `llm_briefing` |
| 静默窗、locale、`/plan` 管理员 | ✓ | `quiet_hours`、`config` |

## Phase B — 本次提交补充（工程可验收）

| 能力 | 说明 |
|------|------|
| API 错误 JSON 信封 | `{"schema_version":1,"error":{...}}` 统一 4xx/5xx/422 |
| 多 API Key | `SIGNALX_API_KEYS` 逗号列表，与 `SIGNALX_API_KEY` 并集 |
| 评分证据入库 | `chain_signal_json` / `x_signal_json` 写入；API 透出 |
| §9.1 体验控件（Bot） | `/cap`、`/brief`、`/digest_size`；每日即时条数上限；强制模板跳过 LLM；日报长度档位 |
| SQLite 备份 CLI | `uv run alphaengine backup`（兼容 `uv run signalx backup`） |
| 主 Backlog | 本文档 + 路线图引用 |

## Phase C — 需产品决策 + 外部依赖（不在「单次 PR」假装完成）

| 能力 | 阻塞/前置 |
|------|-----------|
| **Stripe / 法币订阅** | **当前不做**；若未来做法币再评估。订阅付费以 **加密货币** 为既定方向（自建或使用第三方 crypto checkout，与 `plan`/entitlement 对齐属独立里程碑） |
| **Web 控制台** | 前端栈、账号体系（TG OAuth / Magic link）、 hosting |
| **Copilot / 工具链** | 工具清单、配额、提示词与合规、独立计费 SKU |
| **P2 Signal Engine 完整** | 证据图、可解释 score 产品化、去噪聚合 v1、内部 SLI 与抽检系统 |
| **Redis / 网关级限流** | 部署拓扑、多 worker、防伪造 X-Forwarded-For 策略 |
| **运维** | 备份调度、告警 OnCall、成本看板（抓取/LLM/Apify） |
| **MCP / 流式 / 数据集** | 协议选型、许可与合规审查 |

## Phase D — 建议交付顺序（执行用）

1. **Entitlement 真源（加密支付）**：链上/第三方 **crypto 支付确认** → DB 权益表 → 推送/API 前校验（**非** Stripe；实现形态待定）。
2. **Web 只读 MVP**：**本仓库已具备本机控制台** `uv run alphaengine-web`（兼容 `uv run signalx-web`；服务端代理 v1，默认 `127.0.0.1:8788`；**不含**托管、账号/登录）。完整「托管前端 + 登录」仍属 Phase C。
3. **Signal Engine v1**：与 [signal-engine-design](./2026-03-20-alphaengine-signal-engine-design.md) 对齐；**本仓库已具备** 交易所域 `engine_signals` 表、可配置 JSON 权重、`/v1/engine_signals`、Webhook `engine_signal` 块；链上域评分仍走 `scored_signals`（对照 [engine-chain-tier-map](./2026-03-20-alphaengine-engine-chain-tier-map.md)）。**去噪 v1（交易所引擎）**：已支持可配置 **`merge_window_minutes`** 内同 `merge_key` 折叠。**Fusion v1**：`FUSED_LISTING_ONCHAIN`（所上 `EXCHANGE_LISTING` 与 `scored_signals` 同 symbol、时间窗内、档位达阈值）写入 `engine_signals`，由 `signal_engine_fusion` + 流水线双向触发。
4. **规模化 API**：密钥轮转、按用量计费；**本仓库已支持可选 `SIGNALX_API_REDIS_URL` 的 Redis 滑动限流**（多 worker），其余项仍属产品化阶段。

---

**结论**：「全部实现」在工程上等于 **多季度 × 多职能**；本仓库可持续交付 **Phase B 及以前** 的竖切；**Phase C** 需在独立里程碑中立项（合同、账号、合规），不宜与 Bot 核心混在同一发布列车里绑死。
