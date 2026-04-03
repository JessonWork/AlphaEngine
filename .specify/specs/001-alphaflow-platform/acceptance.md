# Acceptance Criteria — 001-alphaflow-platform

> 每个 **US** 须在下表中有可测条件；发布前产品/QA 勾选。**证据**：测试日志、`./scripts/ci.sh`、`./scripts/verify-us1.sh`，或 `quickstart.md` 对应章节。  
> **架构正文**：[ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) — 下列 **INV** 为工程/文档默认，与 US 级 AC 同时成立。

## 架构不变量（全局 · 与 ARCHITECTURE.md 互证）

| INV-ID | 条件 | 依据文档 |
|--------|------|-----------|
| **INV-1** | **价值流**为：情报事实 → 分析（信号/策略/回测）→ **风控闸门** → 执行（在授权内）；**Agent/Copilot 不替代** Python 管道对 **事实入库、档位、推送门控** 的裁决 | §3.1、§5.4 |
| **INV-2** | **Execution** 默认 **不托管、不默认实盘**；`live_trading_allowed()` 默认 **False**（直至产品与运维策略另行开启） | §7、§8；US-4 |
| **INV-3** | 进入 **可成交 / production-eligible** 执行路径前须满足 **H-1**（至少一类 Harness 验证留痕）与 **H-2**（留痕可关联 `feature_manifest_hash`、策略 version、`intent_id`）；**当前已实现迭代**以契约、回测版本锁、INTENT 状态机与策略为 **最低工程证据**，全量 Assurance 按 **P3.5 / P-8** 扩展 | §9、§11 |
| **INV-4** | 浏览器侧 **不得** 将生产环境 **Python `SIGNALX_API_KEY`** 长期打入公网包；**PoC** 仅 `VITE_*`，见安全任务与 Web 文档 | §5.3 |

---

## US-1：经 TS 网关访问只读数据

| AC-ID | Given | When | Then | 证据（工程） |
|-------|--------|------|------|----------------|
| A-1.1 | Python API 可用；TS 已启动 | 调用 TS `GET /health` | 200；**`gateway_ok`**；**`ok`** 全栈健康；**`python_health`** 含上游 JSON；**`python_api_base`** | `verify-us1.sh`；`services/api-ts/test/health-merge.test.ts` |
| A-1.2 | 有效 API Key | `GET /v1/announcements?limit=1` 经 TS | 与直连 Python 同 schema；401/403 行为一致 | `verify-us1.sh`；`tests/test_api_server.py` |
| A-1.3 | 无效 Key | 同上 | 401；无堆栈泄露 | `verify-us1.sh`（无效 `X-API-Key`） |
| A-1.4 | 有效 Key；`items` 非空（任一 feed） | `GET /v1/signals` 经 TS | 每条含 **`UnifiedSignalItem`** 字段；**`valid_to`** 键存在；**`surface_type=flow`** 时 **`valid_to`** 非空（与 `valid_from+24h` 一致）；可按首条 **`signal_id`（ULID）** 再 `GET ?signal_id=` 得单条 **`item`** | `verify-us1.sh`；`tests/unit/test_v1_signals_contract.py` |
| A-1.5 | 有效 Key | `POST /v1/harness/verification-traces` 经 TS（replay 体） | 200；`item.trace_id`；`payload` 回显 `input_ref` 等 | `verify-us1.sh`；`tests/unit/test_harness_h2_trace.py` |

---

## US-2：Web 机会流

| AC-ID | Given | When | Then | 证据（工程） |
|-------|--------|------|------|----------------|
| A-2.1 | Web 构建通过 | 打开首页 | 列表可调通或显式空状态（非 5xx） | `apps/web`：`npm run build` 与 **`npm run test:e2e`**（均已入 `./scripts/ci.sh`） |
| A-2.2 | 有 Signal 数据 | 筛选链/类型 | 请求与 `feed`/`chain` 一致；展示 **Flow/Event** 标签与 `schema_version`；列表行可展示 **ULID** 与 **有效窗口**（`valid_from`→`valid_to`，与 PRD-AlphaEngine §5 / OpenAPI 一致）；可选 **Agent 工具** 标签调 `/agent/invoke` | `App.tsx`；`GET /v1/signals` |
| A-2.3 | — | 检查网络面板 | 无浏览器直连 Python API（除非文档豁免期） | `WEB-BOT-DUAL-ENTRY.md`；默认 `VITE_API_BASE` 指向 TS |

---

## US-3：Strategy + Backtest

| AC-ID | Given | When | Then | 证据（工程） |
|-------|--------|------|------|----------------|
| A-3.1 | 策略草稿合法 | 保存 | `status=draft` 可加载 | `tests/test_strategy_t040.py`；`Storage.strategy_*` |
| A-3.2 | 锁定特征 manifest | 提交回测 | `BacktestRun` 含 `feature_manifest_hash` | `tests/test_backtest_t041.py`；OpenAPI `BacktestCreateRequest` |
| A-3.3 | 回测成功 | 拉取结果 | JSON 含 ROI、Sharpe、max_drawdown、win_rate、`kernel` | `tests/test_api_server.py::test_v1_backtests_create_and_get`；`BacktestMetrics` |

---

## US-4：半自动 Execution（闸门开启后）

| AC-ID | Given | When | Then | 证据（工程） |
|-------|--------|------|------|----------------|
| A-4.0 | 任意 | 调 `live_trading_allowed()` | 默认 **False**（未合规则不接交易所） | `execution/policy.py`；`tests/test_execution_policy.py` |
| A-4.1 | INTENT 未 `confirmed` | `intent_allows_live_submit(row)` | **False** | `execution/guards.py`；`tests/test_execution_intent_t060.py` |
| A-4.2 | 有效 Key | `POST /v1/execution/intents` + transition | 状态 **draft→pending_confirm→confirmed**；`confirmed_at` 有值 | `tests/test_execution_intent_t060.py`；OpenAPI `ExecutionIntent*` |
| A-4.3 | 非法迁移 | `transition` 不允许的动作 | HTTP **400** | `intent_fsm.resolve_transition` |
| A-4.4 | 超风控 / 实盘 | 对接交易所适配器 | 须 **另设**合规与 `live_trading_allowed()`；本迭代 **无** 默认报单 | `EXECUTION-LAYER-DESIGN.md` |

---

## US-5：Agent

| AC-ID | Given | When | Then | 证据（工程） |
|-------|--------|------|------|----------------|
| A-5.1 | 有效 Key | `POST /agent/invoke`，body `tool=search_signals` | 200；`tool_results` 含与 `/v1/signals` 同形列表或空列表 | `tests/test_api_server.py`；`verify-us1.sh`（*LLM 多轮对话见后续 US-5 扩展*） |
| A-5.2 | 无/无效 API Key | 调用 invoke 或只读路径 | 401；TS 不应「代为成功」绕过鉴权 | `verify-us1.sh`；`tests/test_api_server.py` |

---

## US-6：Telegram 与 Web（单产品 · 双入口）

| AC-ID | Given | When | Then | 证据（工程） |
|-------|--------|------|------|----------------|
| A-6.1 | 同一 Signal 两入口 | Web 与 Bot 展示 | **Flow/Event** 与数据来源可区分 | `apps/web` 标签；API `surface_type` / `feed` |
| A-6.2 | 文档 | 新用户阅读 | 能理解 **同一 AlphaEngine** 下 Web 与 Bot **渠道**差异及密钥边界 | [`docs/product/WEB-BOT-DUAL-ENTRY.md`](../../docs/product/WEB-BOT-DUAL-ENTRY.md) |

---

## 全局质量门禁（每个 Release）

- [x] `uv run pytest` 全绿（CI：`./scripts/ci.sh`）
- [x] `services/api-ts`：`npm run build` + `npm test`（已入 `ci.sh`）
- [x] `apps/web`：`npm run build` + **`npm run test:e2e`（Playwright；已入 `ci.sh`）**
- [x] 上表 **INV-1～INV-4** 与 [ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md) **无冲突**（发版前 TL 确认；仅文档变更也须过 `SPEC-SYNC`）
- [x] `constitution.md` 工程自检（2026-04）：§2 入口/Execution、§3 密钥与披露 — 与 `docs/architecture/ARCHITECTURE.md` / `EXECUTION-LAYER-DESIGN` / `WEB-BOT-DUAL-ENTRY` 一致；**法务裁定仍以 constitution 正文为准**
- [x] PRD §9.3 **投资类指标**未对用户作收益承诺展示：`apps/web` 页脚披露（非投顾、历史不代表未来）；列表文案无胜率/收益类承诺

---

**acceptance 版本**：1.8（A-2.1：Playwright 入 `ci.sh`；余同 v1.7）
