# Assurance 场景与留痕示例（盒 3）

本目录放 **可审计参照物**：与 `POST /v1/harness/verification-traces` 归并后的 `payload` 形状对齐 OpenAPI **`HarnessVerificationPayload`**（见仓库根 `contracts/schemas/openapi-ts.yaml`）。

- **`examples/`**
  - **`replay_listing_flow.min.json`**：仅 **`payload`** 侧字段形状参考（**不能**单独作为 HTTP 体：缺少 `trace_kind` / `feature_manifest_hash` / `strategy_id`）。
  - **`replay_trace_create.full.json`**：满足 API **`HarnessVerificationTraceCreate`** 的 **完整 POST 体**（`trace_kind: replay`），可与 `curl -d @…` 原样提交（请先起 `alphaengine-api` 并设 `SIGNALX_API_KEY`）。
  - **`simulation_listing_flow.min.json`** / **`simulation_trace_create.full.json`**：`simulation` 的 payload 片段与完整 POST 体（须带 `input_ref`，与 strict 门禁一致）。
  - **`risk_check_listing.min.json`** / **`risk_check_trace_create.full.json`**：`risk_check` 形状示例；**不要求** `input_ref`。
- `input_ref` 可指向本仓相对路径或 `fixture://…` 等自定义 URI（接收端只做 **持久化与展示**，不自动读文件）。
- 生产若开启 **`SIGNALX_HARNESS_REQUIRE_INPUT_REF=1`**，则 `trace_kind` 为 **`replay`** 或 **`simulation`** 时，归并后的 `payload` **必须**含非空 **`input_ref`**（顶层字段或 `payload` 内键均可）。

## 本地验收

```bash
# 在项目根；API 已监听 8787 且 .env 已设 SIGNALX_API_KEY
curl -sS -X POST "http://127.0.0.1:8787/v1/harness/verification-traces" \
  -H "Authorization: Bearer ${SIGNALX_API_KEY}" \
  -H "Content-Type: application/json" \
  -d @harness/assurance/scenarios/examples/replay_trace_create.full.json
```

自动化：`pytest tests/unit/test_harness_h2_trace.py` **`test_harness_replay_payload.py`（`*.min.json` + strict）**；经 TS：`./scripts/verify-us1.sh`（**replay 内联 + simulation / risk_check 场景库 `*.full.json`**）。

## H-1 与 INTENT `confirm`（运维 · G-03）

- 环境变量 **`SIGNALX_H1_REQUIRE_TRACE_ON_CONFIRM=1`**：在 **INTENT** 从待确认进入 **`confirm`** 前，校验 **已存在与本 intent 关联的 Harness 留痕**（实现见 `core/api/api_server.py`）。  
- **默认关闭**，避免开发环境误挡；**预发/生产** 若在 **P-8** 下对外承诺可成交路径，应按架构评审 **显式开启** 并监控失败率。  
- 与 **`SIGNALX_HARNESS_REQUIRE_INPUT_REF`**（`replay`/`simulation` 的 `input_ref` 硬校验）独立，可同时或分别开启。

### 与「可成交」双控（代码现状）

- **`SIGNALX_EXECUTION_MODE`**：`off` | `paper` | `live`（见 `core/risk/rules/policy.py`）。  
- **`live_trading_allowed()`**：当前在 **`execution_mode() == "live"` 时仍返回 `False`** — 与 PRD、验收 **A-4.0** 一致；真正放行须未来合规封闭 + 代码变更，**不得**仅靠改环境变量默认真报单。  
- 运维 checklist：**H-1 留痕** + **本闸门** + **PRD §12 披露** 三者独立，发版前在 [`ITERATION-PLAN.md`](../../../docs/product/ITERATION-PLAN.md) §6 **G-07** 项下登记。
