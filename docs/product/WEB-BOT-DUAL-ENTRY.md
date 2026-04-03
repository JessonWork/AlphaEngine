# Web 与 Telegram Bot 双入口（AlphaEngine）

> **场景**：**AlphaEngine** 同一产品下，用户可通过 **浏览器** 或 **Telegram** 触达同一套数据与能力（机会流、推送、可选 Agent）；二者是 **渠道**，不是两个项目或两套需求。  
> **需求真源**：[PRD-AlphaEngine.md](PRD-AlphaEngine.md)；密钥与安全边界以本节与 acceptance **INV-4** 为准。

## Web（`apps/web`）

- **用途**：机会流浏览、筛选、证据链接跳转；未来扩展策略/回测只读视图等。
- **数据路径**：浏览器 → **TypeScript 网关**（`services/api-ts`，默认 `http://127.0.0.1:3000`）→ Python **`alphaengine-api`**（`GET /v1/*` 等；兼容 `signalx-api`）。
- **密钥**：**不得**把生产环境的 Python `SIGNALX_API_KEY` 长期嵌入公网可下载的前端包；本地 PoC 可用 `VITE_ALPHAENGINE_API_KEY`（兼容 `VITE_SIGNALX_API_KEY`）。生产优先 **`VITE_USE_BFF_SESSION=1`** + 网关 **`POST /auth/session`**（见 OpenAPI **`/auth/session`**、`contracts/schemas/openapi-ts.yaml`）。
- **BFF（G-02 · 已实现）**
  - **TS 环境变量**（根目录 `.env.example`）：`SIGNALX_TS_BROWSER_GATE_PASSWORD`（浏览器登录口令，≠ API Key）、网关侧 **`SIGNALX_API_KEY`**（注入 Python）、可选 `SIGNALX_TS_SESSION_TTL_SECONDS`、`SIGNALX_TS_COOKIE_SECURE`、`SIGNALX_TS_CORS_ORIGIN`（跨域 SPA 必填具体 Origin）。
  - **前端**：`VITE_USE_BFF_SESSION=1` 且不在构建产线写入 `VITE_*` Key；登录后请求带 `credentials: 'include'`。
  - **烟测**：若 `.env` 已设门口令，运行 `./scripts/verify-us1.sh` 将额外校验 **Cookie → `/v1/announcements`**（无 `X-API-Key`）。
- **自查清单（上线前）**
  - [ ] 生产构建产物中无可逆向的 **`VITE_ALPHAENGINE_API_KEY` / `VITE_SIGNALX_API_KEY`**（或构建管线显式为空；`npm run build` 已对「有 Key 且无 BFF」打印 **G-02 告警**，流水线建议 `VITE_ENFORCE_NO_BROWSER_KEY=1`，与 **`scripts/ci.sh`** 一致）。
  - [ ] HTTPS 场景下酌情开启 **`SIGNALX_TS_COOKIE_SECURE=1`**。
  - [ ] **`SIGNALX_TS_CORS_ORIGIN`** 为明确前端源，勿长期 `*` 配 `credentials`。
  - [ ] 浏览器口令与 API Key **分责轮换**；口令泄漏只影响会话而非直接等同于 API Key（仍应尽快轮换并审计 Cookie 滥用）。

## Telegram Bot（`alphaengine` CLI / `core/intelligence/delivery/bot.py`）

- **用途**：即时推送、日报/静默窗、`/research` 投研对话、订阅与收款引导等。
- **数据路径**：Bot 进程与 **`Storage` 同源**（**同一 `DATABASE_URL` / PostgreSQL**）；与 Web 经 API 读到的是同一套事实。pytest 须配置可写 **PostgreSQL**（与 CI 一致）。

## 信号类型（避免混用口径）

- **Flow（`surface_type=flow`）**：链上评分快照等 **持续性态势**（如 `scored_signals` 聚合展示）。
- **Event（`surface_type=event`）**：交易所侧 **离散事件**（如 `engine_signals` 公告/上下架类）。

Web 列表与 OpenAPI `UnifiedSignalItem.surface_type` 对齐；筛选「链上 / 引擎」即按数据源与表面类型区分。

**版本**：0.5（文案统一为 AlphaEngine 单产品线；与 `ITERATION-PLAN` §6 对齐）
