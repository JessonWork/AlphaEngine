# Web 前端（Vite + React）

对接 **`services/api-ts`**，默认 **不直连** Python `8787`（仅访问 `VITE_API_BASE`，由网关转发 `/v1/*`）。**公网勿使用 `VITE_*` 投递生产密钥** — 见 [架构 §2.1](../../docs/architecture/ARCHITECTURE.md) 与 [WEB-BOT-DUAL-ENTRY.md](../../docs/product/WEB-BOT-DUAL-ENTRY.md)。

**G-02（生产构建）**：`npm run build` 在 `mode=production` 下，若设置了 `VITE_ALPHAENGINE_API_KEY` / `VITE_SIGNALX_API_KEY` 且 **未** `VITE_USE_BFF_SESSION=1`，将 **打印告警**；流水线可设 **`VITE_ENFORCE_NO_BROWSER_KEY=1`**（`ci.sh` 已启用）直接 **失败构建**，防止密钥被打进 `dist/`。

## 本地运行

```bash
cp .env.example .env.local
# 编辑 .env.local：填入与项目根 SIGNALX_API_KEY 一致的 VITE_ALPHAENGINE_API_KEY（仅本机；兼容 VITE_SIGNALX_API_KEY）
npm ci
npm run dev
```

烟测（需已 `npm ci`；**mock** `127.0.0.1:3000/health`，无需真实 TS/Python）：

```bash
npx playwright install   # 首次
npm run test:e2e
```

先启动 `uv run alphaengine-api` 与 `cd services/api-ts && npm run dev`。

## 与规格的对应

- **US-2**：`GET /v1/signals` 统一视图；类型（全部 / 链上 flow / 交易所 event）、链筛选、`schema_version` 与 evidence 链接；无 Key 时仅校验 TS **`GET /health`（网关会探测 Python；首屏含 `gateway_ok`/管道轮次摘要、**`source_health` 只读表**、可展开 **`python_health` JSON）**。  
- **后续**（`tasks.md`）：Playwright、e2e、BFF 鉴权（去掉浏览器内 Key）。

## 文档

- [quickstart §US-2](../../specs/001-alphaflow-platform/quickstart.md)
- [系统架构](../../docs/architecture/ARCHITECTURE.md)
