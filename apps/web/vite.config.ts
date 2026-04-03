import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

/**
 * 本地 `npm run dev`：可配合 `VITE_DEV_PROXY_API=1` 将 `/health`、`/v1`、`/agent`
 * 代理到 TS 网关（默认 3000），便于与 **同源** 联调（完整 BFF 仍见 ARCHITECTURE §5.3）。
 */
const TS_TARGET = process.env.VITE_PROXY_TARGET ?? "http://127.0.0.1:3000";

/**
 * G-02：生产 `vite build` 若同时存在内联 `VITE_*` API Key 且未启用 BFF，存在密钥进静态包风险。
 * - 默认：**warn**
 * - `VITE_ENFORCE_NO_BROWSER_KEY=1`：**fail**（CI / 预发建议开启）
 */
function browserKeyGuard(): Plugin {
  return {
    name: "alphaengine-browser-key-guard",
    configResolved(config) {
      if (config.command !== "build" || config.mode !== "production") {
        return;
      }
      const key = (
        process.env.VITE_ALPHAENGINE_API_KEY ||
        process.env.VITE_SIGNALX_API_KEY ||
        ""
      ).trim();
      const bff = (process.env.VITE_USE_BFF_SESSION || "").trim() === "1";
      const enforce = (process.env.VITE_ENFORCE_NO_BROWSER_KEY || "").trim() === "1";
      if (!key || bff) {
        return;
      }
      const msg =
        "[AlphaEngine G-02] 生产构建检测到 VITE_* API Key 且未设置 VITE_USE_BFF_SESSION=1，静态资源可能泄露密钥。请改用 BFF（WEB-BOT-DUAL-ENTRY.md），或仅用于 `vite dev` / `mode=development`。";
      if (enforce) {
        throw new Error(msg);
      }
      console.warn("\n\x1b[33m%s\x1b[0m\n", msg);
    },
  };
}

export default defineConfig({
  plugins: [react(), browserKeyGuard()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/health": { target: TS_TARGET, changeOrigin: true },
      "/v1": { target: TS_TARGET, changeOrigin: true },
      "/agent": { target: TS_TARGET, changeOrigin: true },
    },
  },
});
