/**
 * G-02：BFF Cookie 会话与上游 X-API-Key 注入。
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

test("POST /auth/session 401 on wrong password", async () => {
  app = buildApp({
    logger: false,
    bffOverride: {
      serverApiKey: "up-key",
      browserGatePassword: "gate-secret",
      sessionTtlSec: 3600,
    },
  });
  await app.ready();
  const res = await app.inject({
    method: "POST",
    url: "/auth/session",
    headers: { "content-type": "application/json" },
    payload: { password: "nope" },
  });
  assert.equal(res.statusCode, 401);
});

test("POST /auth/session sets cookie; /v1 proxy injects X-API-Key", async () => {
  const seen: { url: string; headers: Headers }[] = [];
  app = buildApp({
    pythonApiBase: "http://py.stub",
    logger: false,
    bffOverride: {
      serverApiKey: "injected-secret",
      browserGatePassword: "gate-ok",
      sessionTtlSec: 7200,
    },
    fetchImpl: async (url, init) => {
      const h = (init?.headers ?? new Headers()) as Headers;
      seen.push({ url: String(url), headers: h });
      if (String(url).startsWith("http://py.stub/v1/announcements")) {
        assert.equal(h.get("x-api-key"), "injected-secret");
        return new Response(
          JSON.stringify({ schema_version: 1, items: [] }),
          { status: 200, headers: { "content-type": "application/json" } },
        );
      }
      return new Response("nope", { status: 404 });
    },
  });
  await app.ready();
  const login = await app.inject({
    method: "POST",
    url: "/auth/session",
    headers: { "content-type": "application/json" },
    payload: { password: "gate-ok" },
  });
  assert.equal(login.statusCode, 200);
  const setCookie = login.headers["set-cookie"];
  assert.ok(setCookie);
  const cookieLine = Array.isArray(setCookie) ? setCookie[0] : setCookie;
  assert.ok(cookieLine?.includes("alphaengine_bff_session="));

  const api = await app.inject({
    method: "GET",
    url: "/v1/announcements?limit=1",
    headers: { cookie: cookieLine!.split(";")[0]! },
  });
  assert.equal(api.statusCode, 200);
  assert.equal(seen.length, 1);
});

test("POST /auth/session 503 when gate password not configured", async () => {
  app = buildApp({
    logger: false,
    bffOverride: {
      serverApiKey: "k",
      browserGatePassword: "",
    },
  });
  await app.ready();
  const res = await app.inject({
    method: "POST",
    url: "/auth/session",
    headers: { "content-type": "application/json" },
    payload: { password: "x" },
  });
  assert.equal(res.statusCode, 503);
});
