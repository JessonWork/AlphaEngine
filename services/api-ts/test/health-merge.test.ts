/**
 * /health 合并上游 Python 响应（无需真实 Python）。
 */
import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { buildApp } from "../src/app.js";

let app: ReturnType<typeof buildApp>;

afterEach(async () => {
  if (app !== undefined) {
    await app.close();
  }
});

test("GET /health forwards to Python /health and sets ok from upstream", async () => {
  const seen: string[] = [];
  app = buildApp({
    pythonApiBase: "http://py.stub",
    fetchImpl: async (url, init) => {
      seen.push(String(url));
      if (String(url) === "http://py.stub/health") {
        assert.equal(init?.method, "GET");
        return new Response(
          JSON.stringify({
            ok: true,
            service: "alphaengine",
            db_ok: true,
            pipeline_exchange_round: { kind: "exchange", finished_at: "2026-04-02T00:00:00Z" },
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      return new Response("not found", { status: 404 });
    },
    logger: false,
  });
  await app.ready();
  const res = await app.inject({ method: "GET", url: "/health" });
  assert.equal(res.statusCode, 200);
  assert.equal(seen[0], "http://py.stub/health");
  const j = res.json() as {
    ok: boolean;
    gateway_ok: boolean;
    python_reachable: boolean;
    python_health?: Record<string, unknown>;
    service: string;
  };
  assert.equal(j.gateway_ok, true);
  assert.equal(j.ok, true);
  assert.equal(j.python_reachable, true);
  assert.equal(j.service, "alphaengine-api-ts");
  assert.equal(j.python_health?.service, "alphaengine");
  assert.equal(
    (j.python_health?.pipeline_exchange_round as { kind?: string })?.kind,
    "exchange"
  );
});

test("GET /health ok false when upstream ok false", async () => {
  app = buildApp({
    pythonApiBase: "http://py.stub",
    fetchImpl: async (url) => {
      if (String(url) === "http://py.stub/health") {
        return new Response(
          JSON.stringify({ ok: false, db_ok: false }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      return new Response("", { status: 404 });
    },
    logger: false,
  });
  await app.ready();
  const res = await app.inject({ method: "GET", url: "/health" });
  assert.equal(res.statusCode, 200);
  const j = res.json() as {
    ok: boolean;
    gateway_ok: boolean;
    python_health?: { ok: boolean };
  };
  assert.equal(j.gateway_ok, true);
  assert.equal(j.ok, false);
  assert.equal(j.python_health?.ok, false);
});

test("GET /health ok false when upstream unreachable", async () => {
  app = buildApp({
    pythonApiBase: "http://py.stub",
    fetchImpl: async () => {
      throw new Error("ECONNREFUSED");
    },
    logger: false,
  });
  await app.ready();
  const res = await app.inject({ method: "GET", url: "/health" });
  assert.equal(res.statusCode, 200);
  const j = res.json() as {
    ok: boolean;
    gateway_ok: boolean;
    python_reachable: boolean;
    python_health_error?: string;
  };
  assert.equal(j.gateway_ok, true);
  assert.equal(j.ok, false);
  assert.equal(j.python_reachable, false);
  assert.match(j.python_health_error ?? "", /ECONNREFUSED/);
});
