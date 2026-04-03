import { defineConfig, devices } from "@playwright/test";

/**
 * US-2 / T-033：可选 e2e。默认 `npm run build` + `vite preview` 自举。
 * 首次：`cd apps/web && npx playwright install chromium`
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: [["list"]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: "http://127.0.0.1:4174",
    trace: "on-first-retry",
  },
  webServer: {
    command:
      "VITE_ALPHAENGINE_API_KEY=playwright-e2e npm run build && npx vite preview --host 127.0.0.1 --port 4174 --strictPort",
    url: "http://127.0.0.1:4174/",
    reuseExistingServer: !process.env.CI,
    timeout: 180_000,
  },
});
