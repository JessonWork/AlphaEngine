# AlphaEngine API + Agent Layer (TypeScript)

目标架构中的 **用户接口与会话入口**：鉴权、限流、Agent 编排与 **对 Python 后端的受控调用**。  
当前为 **阶段 P0**：健康检查 + 将 **`GET` / `POST /v1/*`**（含 **`/v1/harness/verification-traces`** 等写路径）转发到 Python [`alphaengine-api`](../../README.md)（`ALPHAENGINE_PYTHON_API_BASE` 或 `SIGNALX_PYTHON_API_BASE`）。

## 前提

- Node.js **≥ 20**
- 若需代理：`uv run alphaengine-api`（Python 监听默认 `127.0.0.1:8787`），并配置 `SIGNALX_API_KEY` 等（见根目录 `.env.example`）

## 安装与运行

```bash
cd services/api-ts
npm install
npm run dev
```

- 网关：`http://127.0.0.1:3000/health`（`GET`：向 **`SIGNALX_PYTHON_API_BASE`/health** 探测；**`gateway_ok`** 恒 `true`（网关已响应）；**`ok`** 表示 **全栈**健康；上游完整 JSON 在 **`python_health`**，失败见 **`python_health_error`**；OpenAPI **`HealthGatewayTs`**）
- 示例（与 Python 一致，经网关）：  
  `curl -H "X-API-Key: $SIGNALX_API_KEY" http://127.0.0.1:3000/v1/announcements?limit=1`

## 测试

```bash
cd services/api-ts
npm ci   # 或 npm install
npm test       # node:test + tsx（Webhook 出站类型、Fastify 转发等）
npm run build  # tsc；发版或与 OpenAPI `exports` 对齐 `dist/` 前建议跑
```

仓库根目录执行 **`bash scripts/quick-verify.sh`** 时会对本目录 **`npm ci` + `npm test`**（不跑 `build`），与 OpenAPI 镜像校验、Python 单元测、Web 烟测一并作为提交前轻量门禁。

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `SIGNALX_PYTHON_API_BASE` | `http://127.0.0.1:8787` | Python 只读 API 根 URL |
| `SIGNALX_TS_API_HOST` | `127.0.0.1` | 本服务监听地址 |
| `SIGNALX_TS_API_PORT` | `3000` | 本服务端口 |

## 出站 Webhook 类型（002）

Python 管道投递的 JSON **不经过** 本网关；TypeScript 订阅方可使用源码中与 OpenAPI 对齐的类型：

- **`src/webhook-outbound.ts`** — `IntelligenceSummary`、`WebhookExchangeAnnouncement`、`WebhookChainSignal`、`WebhookEngineFusion`、`webhookPayloadKind()`。

真源契约：`contracts/schemas/openapi-ts.yaml`（`WebhookOutboundPayload` · **0.1.14+**）。

构建后（`npm run build`）可由子路径导入（与本包 `name` 一致时）：

```ts
import {
  webhookPayloadKind,
  type WebhookOutboundPayload,
} from "@alphaengine/api-gateway/webhook-outbound";
```

## 下一步（架构）

见 [docs/architecture/ARCHITECTURE.md](../../docs/architecture/ARCHITECTURE.md)。
