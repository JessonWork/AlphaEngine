/**
 * T-052：TS 网关 mock 上游 fetch（无需真实 Python / LLM）。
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

test("POST /agent/invoke forwards JSON body and auth headers to Python base URL", async () => {
  const seen: { url: string; init?: RequestInit }[] = [];
  app = buildApp({
    pythonApiBase: "http://py.stub",
    fetchImpl: async (url, init) => {
      seen.push({ url: String(url), init });
      return new Response(
        JSON.stringify({
          schema_version: 1,
          route: "tool:search_signals",
          assistant: { role: "assistant", content: "ok" },
          tool_results: [],
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      );
    },
    logger: false,
  });
  await app.ready();
  const res = await app.inject({
    method: "POST",
    url: "/agent/invoke",
    headers: {
      authorization: "Bearer test-token",
      "content-type": "application/json",
    },
    payload: { tool: "search_signals", arguments: { limit: 3 } },
  });
  assert.equal(res.statusCode, 200);
  assert.equal(seen.length, 1);
  assert.equal(seen[0]?.url, "http://py.stub/agent/invoke");
  assert.equal(seen[0]?.init?.method, "POST");
  const h = (seen[0]?.init?.headers ?? null) as Headers;
  assert.equal(h.get("authorization"), "Bearer test-token");
  const body = res.json() as { route: string };
  assert.equal(body.route, "tool:search_signals");
});

test("POST /v1/harness/verification-traces forwards to Python with same path and JSON body", async () => {
  const seen: { url: string; init?: RequestInit }[] = [];
  app = buildApp({
    pythonApiBase: "http://py.stub",
    fetchImpl: async (url, init) => {
      seen.push({ url: String(url), init });
      return new Response(
        JSON.stringify({
          schema_version: 1,
          item: {
            trace_id: 7,
            trace_kind: "risk_check",
            intent_id: null,
            feature_manifest_hash: "abcdabcdabcdabcdabcdabcdabcdabcd",
            strategy_id: "s",
            strategy_version: 1,
            payload: {},
            created_at: "2026-04-02T00:00:00",
          },
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      );
    },
    logger: false,
  });
  await app.ready();
  const res = await app.inject({
    method: "POST",
    url: "/v1/harness/verification-traces",
    headers: {
      authorization: "Bearer hk",
      "content-type": "application/json",
    },
    payload: {
      trace_kind: "risk_check",
      feature_manifest_hash: "abcdabcdabcdabcdabcdabcdabcdabcd",
      strategy_id: "s",
    },
  });
  assert.equal(res.statusCode, 200);
  assert.equal(seen.length, 1);
  assert.equal(
    seen[0]?.url,
    "http://py.stub/v1/harness/verification-traces"
  );
  assert.equal(seen[0]?.init?.method, "POST");
  const j = res.json() as { item: { trace_id: number } };
  assert.equal(j.item.trace_id, 7);
});

test("GET /v1/harness/verification-traces forwards query string", async () => {
  const seen: string[] = [];
  app = buildApp({
    pythonApiBase: "http://py.stub",
    fetchImpl: async (url) => {
      seen.push(String(url));
      return new Response(
        JSON.stringify({ schema_version: 1, items: [] }),
        { status: 200, headers: { "content-type": "application/json" } }
      );
    },
    logger: false,
  });
  await app.ready();
  const res = await app.inject({
    method: "GET",
    url: "/v1/harness/verification-traces?intent_id=3&limit=10",
    headers: { "x-api-key": "k" },
  });
  assert.equal(res.statusCode, 200);
  assert.equal(seen[0], "http://py.stub/v1/harness/verification-traces?intent_id=3&limit=10");
});
