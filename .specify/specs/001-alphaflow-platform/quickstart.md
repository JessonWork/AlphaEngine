# Quickstart & Verification — 001-alphaflow-platform

> Spec Kit：`quickstart.md` 提供 **可重复验证步骤**（含手动与命令）。与 `acceptance.md` 的 Given/When/Then 对应。  
> **拓扑与密钥**：进程分层与 **`VITE_*` / `SIGNALX_API_KEY` 边界**见 [ARCHITECTURE.md §5](../../docs/architecture/ARCHITECTURE.md)。

## 环境

- Python 3.11+，`uv`  
- Node 20+；`services/api-ts` 执行过一次 `npm ci`（或 `npm install`）

## US-1：经 TS 访问 Python 只读 API

**Given** 项目根 `.env`（勿提交）已配置 `SIGNALX_API_KEY`；Python **`alphaengine-api`** 监听 `127.0.0.1:8787`（与 `SIGNALX_PYTHON_API_BASE` 默认一致；兼容 `signalx-api`）

**When**

```bash
# 终端 A（项目根，加载 .env）
set -a && source .env && set +a   # Windows 请自行导出环境变量
uv run alphaengine-api

# 终端 B
cd services/api-ts && npm run dev   # 默认 http://127.0.0.1:3000

# 终端 C（项目根，同样加载 .env）
set -a && source .env && set +a
curl -s http://127.0.0.1:3000/health
curl -s -H "X-API-Key: $SIGNALX_API_KEY" \
  "http://127.0.0.1:3000/v1/announcements?limit=1"
```

**一键校验（T-021）**：在 A/B 均已启动、且已 `source .env` 的前提下：

```bash
chmod +x scripts/verify-us1.sh   # 首次
./scripts/verify-us1.sh
```

脚本会额外校验：**无效 Key → 401**、`GET /v1/signals`（有数据时检查 **`UnifiedSignalItem.valid_to`**；`listing_flow` 须非空）、`GET /v1/signals?signal_id=`（与首条 ULID 对照）、**`POST /v1/harness/verification-traces`** 与列表、`POST /agent/invoke`（`search_signals` 等）及 Agent 路径 **401**。可选：自定义 TS 地址 `SIGNALX_TS_URL=http://127.0.0.1:3000`。**最后再跑 Shell 层 `health-check all`**：`VERIFY_US1_RUN_HEALTH_CHECK_ALL=1 ./scripts/verify-us1.sh`（见 `docs/operations/HEALTH-RUNBOOK.md`）。**可选 G-04**：`VERIFY_US1_RUN_PROM_EXPORT=1 ./scripts/verify-us1.sh` 在 US-1 通过后以 TS `/health` 校验 **Prometheus textfile 导出**（须 `python3`）。**可选 F-04**：`VERIFY_US1_RUN_STRATEGY_BACKTEST_LIST=1 ./scripts/verify-us1.sh` 经 TS 校验 **GET `/v1/strategies`** 与 **GET `/v1/backtests`**。**可选 F-05**：`VERIFY_US1_RUN_EXECUTION_INTENTS_LIST=1 ./scripts/verify-us1.sh` 经 TS 校验 **GET `/v1/execution/intents`**。特征 manifest → 回测叙述见 `docs/architecture/FEATURE-MANIFEST-BACKTEST-PATH.md`；其它 `VERIFY_US1_*` 见 `docs/operations/HEALTH-RUNBOOK.md`。

**Then**

- TS `health` 返回 **`gateway_ok: true`**、**`ok: true`**（全栈）、**`python_health`**（上游 JSON）、**`python_api_base`**  
- `/v1/announcements` 经 TS 为 HTTP 200，JSON 根级含 `schema_version`（与直连 Python 一致）；可用 `verify-us1.sh` 自动对照

## US-2：Web 机会流（基线）

**When** TS 网关已启动；在项目根 `apps/web` 新建 `.env.local`（勿提交）：

```bash
VITE_API_BASE=http://127.0.0.1:3000
# 仅本地：与 SIGNALX_API_KEY 相同，经 TS 转发（勿用于公网构建）
# VITE_ALPHAENGINE_API_KEY=your_key
# VITE_SIGNALX_API_KEY=your_key   # 兼容旧名
npm ci
npm run dev
```

浏览器打开 Vite 提示的地址（默认 `http://127.0.0.1:5173`）。顶部可切换 **机会流** 与 **Agent 工具**（`POST /agent/invoke` 调试：`search_signals` / `list_feature_definitions` / `submit_backtest`）。

**Then** DevTools 网络面板中请求 **仅指向 TS 端口**（`VITE_API_BASE`），无直连 `8787`；机会流请求 **`GET /v1/signals`** 并展示 `schema_version`、类型筛选与证据链接；有 Key 时可点 **详情** 拉 **`GET /v1/signals/{scored|engine}/{row_id}`**（与列表项同契）。命令行示例：

```bash
BASE="${SIGNALX_TS_API:-http://127.0.0.1:3000}"
curl -sS -H "Authorization: Bearer $SIGNALX_API_KEY" \
  "$BASE/v1/signals/scored/1"   # 或 /v1/signals/engine/1
```

（无 Key 时仅校验 `/health`。）

## 全量回归（后端 + 网关 + Web 构建）

```bash
./scripts/ci.sh
```

## US-3：Strategy + Backtest（经 TS，与 `acceptance` A-3.x 一致）

**前提**：Python **`alphaengine-api`**（或兼容别名 `signalx-api`）与 TS 已按 §US-1 启动；`.env` 中 `SIGNALX_API_KEY` 已导出。数据库中需已存在对应 `strategy_id` / `strategy_version`（本地可先通过存储 API 或测试夹具创建；详见 `tests/test_api_server.py::test_v1_backtests_create_and_get`）。

**When**（`feature_manifest_hash` 为 16 位十六进制，须与策略侧锁定 manifest 一致；占位联调用全 `0` 仅作连通性演示）

```bash
set -a && source .env && set +a
BASE="${SIGNALX_TS_API:-http://127.0.0.1:3000}"
curl -sS -X POST "$BASE/v1/backtests" \
  -H "Authorization: Bearer $SIGNALX_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"strategy_id":"YOUR_STRATEGY_ID","strategy_version":1,"feature_manifest_hash":"0000000000000000"}'
```

**Then**：HTTP 200；JSON 根级含 `schema_version`；`item` 含 `status`、`metrics`（含 `kernel` 等）。用返回的 `id` 调 `GET $BASE/v1/backtests/{id}`。

## US-4：Execution INTENT（半自动；实盘仍默认关闭）

与 `acceptance` A-4.2 一致：创建 INTENT 后依次 `submit_for_confirm`、`confirm`。

```bash
set -a && source .env && set +a
BASE="${SIGNALX_TS_API:-http://127.0.0.1:3000}"
R=$(curl -sS -X POST "$BASE/v1/execution/intents" \
  -H "Authorization: Bearer $SIGNALX_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"local-u1","exchange":"okx","symbol":"BTC-USDT","side":"buy","quantity":"0.001","risk_checks_passed":["tier_ok"]}')
IID=$(python3 -c "import json,sys; print(json.loads(sys.argv[1])['item']['intent_id'])" "$R")
curl -sS -X POST "$BASE/v1/execution/intents/$IID/transition" \
  -H "Authorization: Bearer $SIGNALX_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"submit_for_confirm"}'
curl -sS -X POST "$BASE/v1/execution/intents/$IID/transition" \
  -H "Authorization: Bearer $SIGNALX_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"confirm"}'
curl -sS "$BASE/v1/execution/intents/$IID" -H "Authorization: Bearer $SIGNALX_API_KEY"
```

**Then**：最终 `state` 为 `confirmed` 且含 `confirmed_at`；`live_trading_allowed()` 默认 **False**（A-4.0），本步骤**不**表示已对接交易所报单。

## US-5：Agent

**Agent stub**（经 TS 网关；与 `GET /v1/signals` 同鉴权）：

```bash
curl -sS -X POST "${SIGNALX_TS_API:-http://127.0.0.1:3000}/agent/invoke" \
  -H "Authorization: Bearer ${SIGNALX_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"tool":"search_signals","arguments":{"limit":20,"feed":"all"}}'
```

成功时响应含 `route`、`assistant`、`tool_results[*].data`（与 `/v1/signals` 列表 envelope 同形）。

**特征注册表（第二工具）**：

```bash
curl -sS -X POST "${SIGNALX_TS_API:-http://127.0.0.1:3000}/agent/invoke" \
  -H "Authorization: Bearer ${SIGNALX_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"tool":"list_feature_definitions","arguments":{}}'
```

成功时 `tool_results[0].data` 含 `feature_manifest_hash`、`items`、`count`（与 `scoring.features` 内置定义一致）。

**提交回测（第三工具，须有已存在 `strategy_id`）**：

```bash
curl -sS -X POST "${SIGNALX_TS_API:-http://127.0.0.1:3000}/agent/invoke" \
  -H "Authorization: Bearer ${SIGNALX_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"tool":"submit_backtest","arguments":{"strategy_id":"YOUR_ID","strategy_version":1,"feature_manifest_hash":"0000000000000000"}}'
```

成功时 `tool_results[0].data` 与 `POST /v1/backtests` 响应同形（`schema_version` + `item`）。

---

**quickstart 版本**：1.7（US-2 Web Agent 标签）
