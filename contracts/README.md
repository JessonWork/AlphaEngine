# HTTP 契约（当前）

| 文件 | 说明 |
|------|------|
| [`schemas/openapi-ts.yaml`](schemas/openapi-ts.yaml) | TS 网关 **OpenAPI 3.0.3**：透传路由、BFF、`UnifiedSignalItem`、`IntelligenceSummary`、**出站 Webhook**（`WebhookOutboundPayload` / `Webhook*`，002）等 |

## 双份镜像（须一致）

与 **`.specify/specs/001-alphaflow-platform/contracts/openapi-ts.yaml`** 须 **字节一致**；修改任一侧后执行：

```bash
./scripts/check-openapi-mirror.sh
```

**CI 与轻量门禁**

- **`scripts/ci.sh`** 与 **`scripts/quick-verify.sh`** 均会运行上述镜像校验。  
- **`quick-verify.sh`** 另跑 Python **`tests/unit`**、`services/api-ts` **`npm test`**（tsx 直跑，**不**执行 `tsc`）、`apps/web` Playwright `e2e/smoke.spec.ts`。  
- 全量 TypeScript 构建、Web build 与完整 E2E 仅 **`ci.sh`**（及本地 **`ci-with-local-postgres.sh`**）覆盖。

## 出站 Webhook（Python → 订阅方）

- **不由** TS 网关提供接收端点；契约描述 **Python** `WEBHOOK_URL` POST 的 JSON。
- **TypeScript 订阅方**可在构建本仓库 **`services/api-ts`** 后使用：

  `import { … } from "@alphaengine/api-gateway/webhook-outbound"`

  详见 **[services/api-ts/README.md](../services/api-ts/README.md)**。

## Python 只读 API 对齐

网关与 Python 路径的对照见同目录旁文档（若存在）或 `.specify` 下 **`python-v1-alignment.md`**（OpenAPI `info.description` 亦含索引）。
