import { test, expect } from "@playwright/test";

test.describe("US-2 烟测（Playwright 自启 Vite preview，无需 TS/Python）", () => {
  test("首页可见 AlphaEngine · 机会流与状态横幅", async ({ page }) => {
    await page.goto("/");
    const h1 = page.getByRole("heading", { level: 1 });
    await expect(h1).toContainText("AlphaEngine");
    await expect(h1).toContainText("机会流");
    await expect(page.locator(".banner").first()).toBeVisible();
  });

  test("mock /health 时横幅含 gateway_ok 与管道摘要", async ({ page }) => {
    await page.route("http://127.0.0.1:3000/health", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          ok: true,
          gateway_ok: true,
          service: "alphaengine-api-ts",
          layer: "api+agent",
          python_api_base: "http://127.0.0.1:8787",
          python_reachable: true,
          python_health: {
            ok: true,
            db_ok: true,
            execution_path: {
              auto_submit_from_pipeline: false,
              live_orders_allowed: false,
              mode: "off",
              intent_api_path: "/v1/execution/intents",
            },
            pipeline_exchange_round: {
              kind: "exchange",
              finished_at: "2026-04-02T12:00:00Z",
              sources: { Binance: { ok: true } },
            },
            pipeline_chain_round: null,
            source_health: {
              OKX: { last_items: 2, last_new: 1, last_error: "timeout" },
            },
          },
        }),
      });
    });
    await page.goto("/");
    await expect(page.getByText(/gateway_ok/i).first()).toBeVisible();
    await expect(page.getByText(/管道轮次/i).first()).toBeVisible();
    await expect(page.getByText(/exch=/i).first()).toBeVisible();
    await expect(page.getByText(/M-EXE/i).first()).toBeVisible();
    await expect(
      page.locator("table.health-sources-table").getByRole("cell", { name: "OKX" }),
    ).toBeVisible();
    await page.locator("details.health-raw summary").click();
    await expect(page.locator("details.health-raw pre").getByText("Binance").first()).toBeVisible();
  });

  test("mock TS：策略/回测与执行 INTENT 页签可加载（F-04 / F-05）", async ({
    page,
  }) => {
    const base = "http://127.0.0.1:3000";
    const json = (body: unknown) => ({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(body),
    });

    await page.route(`${base}/health`, async (route) => {
      await route.fulfill(
        json({
          ok: true,
          gateway_ok: true,
          service: "alphaengine-api-ts-mock",
          python_api_base: "http://127.0.0.1:8787",
          python_reachable: true,
          python_health: { ok: true, db_ok: true },
        }),
      );
    });
    await page.route(`${base}/v1/signals*`, async (route) => {
      await route.fulfill(json({ schema_version: 1, items: [] }));
    });
    await page.route(`${base}/v1/strategies*`, async (route) => {
      await route.fulfill(
        json({
          items: [
            {
              strategy_id: "e2e-strategy",
              version: 1,
              status: "draft",
              position_size: "0.1",
              created_at: "2026-04-02T10:00:00Z",
            },
          ],
        }),
      );
    });
    await page.route(`${base}/v1/backtests*`, async (route) => {
      await route.fulfill(
        json({
          items: [
            {
              id: 4201,
              strategy_id: "e2e-strategy",
              strategy_version: 1,
              status: "succeeded",
              feature_manifest_hash: "abcdef0123456789",
              finished_at: "2026-04-02T11:00:00Z",
            },
          ],
        }),
      );
    });
    await page.route(`${base}/v1/execution/intents*`, async (route) => {
      await route.fulfill(
        json({
          schema_version: 1,
          items: [
            {
              intent_id: 7001,
              user_id: "u-e2e",
              exchange: "Bybit",
              symbol: "BTCUSDT",
              side: "buy",
              quantity: "0.01",
              state: "submitted",
              dry_run_submit: { order_id: "dry-e2e-order" },
            },
          ],
        }),
      );
    });

    await page.goto("/");

    await expect(
      page.getByText(/GET \/v1\/signals/).first(),
    ).toBeVisible();

    await page.getByRole("button", { name: "策略 / 回测" }).click();
    await expect(
      page.getByRole("cell", { name: "e2e-strategy", exact: true }).first(),
    ).toBeVisible();
    await expect(page.getByRole("cell", { name: "4201" }).first()).toBeVisible();

    await page.getByRole("button", { name: "执行 INTENT" }).click();
    await expect(page.getByRole("cell", { name: "7001" }).first()).toBeVisible();
    await expect(page.getByRole("cell", { name: "u-e2e" }).first()).toBeVisible();
  });

  test("002 AC-I3.2：机会流列表与详情展示 intelligence_summary（mock API）", async ({
    page,
  }) => {
    const base = "http://127.0.0.1:3000";
    const json = (body: unknown) => ({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(body),
    });

    await page.route(`${base}/health`, async (route) => {
      await route.fulfill(
        json({
          ok: true,
          gateway_ok: true,
          python_health: { ok: true, db_ok: true },
        }),
      );
    });

    const listRow = {
      signal_ref: "scored:42",
      surface_type: "flow",
      feed: "chain",
      title: "E2E I2S 情报行",
      row_id: 42,
      source_table: "scored_signals",
      signal_id: "01E2EINTELTESTULID00SIG0",
      intelligence_summary: {
        intelligence_assessment_id: 7,
        source_agreement: "partial",
        confidence: 0.7123,
        assessment_kind: "chain_pool",
      },
    };

    // glob `signals*` 不匹配 `/signals/scored/42`，须用 RegExp 覆盖列表与单条
    await page.route(
      /^http:\/\/127\.0\.0\.1:3000\/v1\/signals(\?|$|\/)/,
      async (route) => {
        const u = route.request().url();
        if (u.includes("/v1/signals/scored/42")) {
          await route.fulfill(
            json({
              schema_version: 1,
              item: {
                ...listRow,
                type: "listing_flow",
                confidence: 0.55,
              },
            }),
          );
          return;
        }
        await route.fulfill(json({ schema_version: 1, items: [listRow] }));
      },
    );

    await page.goto("/");
    await expect(
      page.getByText(/情报：\s*partial/i).first(),
    ).toBeVisible();
    await page.getByRole("button", { name: "详情（单条 API）" }).click();
    await expect(page.getByText("情报摘要").first()).toBeVisible();
    await expect(page.getByText("source_agreement").first()).toBeVisible();
    await expect(
      page.locator(".detail-panel").getByText("partial").first(),
    ).toBeVisible();
    await expect(
      page.locator(".detail-panel").getByText("0.7123").first(),
    ).toBeVisible();
  });
});
