/**
 * Fastify 网关（可注入 fetch，供集成测 mock 上游 Python）。
 */
import Fastify, { type FastifyReply, type FastifyRequest } from "fastify";

import {
  BFF_SESSION_COOKIE,
  type BffEnv,
  compareGatePassword,
  cookieHeaderLine,
  mintSessionToken,
  parseCookieHeader,
  readBffEnv,
  verifySessionToken,
} from "./bff-session.js";

export type GatewayOptions = {
  pythonApiBase?: string;
  fetchImpl?: typeof fetch;
  logger?: boolean;
  /** 集成测注入 BFF 环境（不与进程 env 混用） */
  bffOverride?: Partial<BffEnv>;
};

function mergeBff(opts: GatewayOptions): BffEnv {
  const d = readBffEnv();
  if (!opts.bffOverride) return d;
  return {
    serverApiKey: opts.bffOverride.serverApiKey ?? d.serverApiKey,
    browserGatePassword:
      opts.bffOverride.browserGatePassword ?? d.browserGatePassword,
    sessionTtlSec: opts.bffOverride.sessionTtlSec ?? d.sessionTtlSec,
    cookieSecure: opts.bffOverride.cookieSecure ?? d.cookieSecure,
    corsOrigin: opts.bffOverride.corsOrigin ?? d.corsOrigin,
  };
}

function rawCookieHeader(
  h: FastifyRequest["headers"],
): string | undefined {
  const c = h["cookie"];
  if (c == null) return undefined;
  return Array.isArray(c) ? c.join("; ") : c;
}

function buildUpstreamAuthHeaders(
  request: FastifyRequest,
  bff: BffEnv,
): Headers {
  const headers = new Headers();
  const h = request.headers;
  const xk = h["x-api-key"];
  const xkVal = xk ? (Array.isArray(xk) ? xk[0] : xk) : "";
  const auth = h["authorization"];
  const authVal = auth ? (Array.isArray(auth) ? auth[0] : auth) : "";

  if (xkVal && String(xkVal).trim()) {
    headers.set("x-api-key", String(xkVal).trim());
  } else if (authVal && String(authVal).trim()) {
    headers.set("authorization", String(authVal).trim());
  } else if (bff.browserGatePassword && bff.serverApiKey) {
    const tok = parseCookieHeader(rawCookieHeader(h)).get(BFF_SESSION_COOKIE);
    if (tok && verifySessionToken(bff.browserGatePassword, tok)) {
      headers.set("x-api-key", bff.serverApiKey);
    }
  }
  return headers;
}

export function buildApp(opts: GatewayOptions = {}): ReturnType<typeof Fastify> {
  const PYTHON_API_BASE = (
    opts.pythonApiBase ??
    process.env.ALPHAENGINE_PYTHON_API_BASE ??
    process.env.SIGNALX_PYTHON_API_BASE ??
    "http://127.0.0.1:8787"
  ).replace(/\/$/, "");
  const fetchFn = opts.fetchImpl ?? globalThis.fetch;
  const bff = mergeBff(opts);

  const app = Fastify({ logger: opts.logger ?? true });

  if (bff.corsOrigin) {
    app.addHook("onRequest", async (request, reply) => {
      reply.header("Access-Control-Allow-Origin", bff.corsOrigin);
      reply.header("Access-Control-Allow-Credentials", "true");
      if (request.method === "OPTIONS") {
        reply.header("Access-Control-Allow-Methods", "GET,POST,OPTIONS");
        reply.header(
          "Access-Control-Allow-Headers",
          "Content-Type, Authorization, X-API-Key",
        );
        reply.code(204).send();
      }
    });
  }

  app.post("/auth/session", async (request, reply) => {
    if (!bff.browserGatePassword) {
      return reply.code(503).send({
        error: "browser_session_disabled",
        detail: "SIGNALX_TS_BROWSER_GATE_PASSWORD not set",
      });
    }
    if (!bff.serverApiKey) {
      return reply.code(503).send({
        error: "gateway_key_missing",
        detail: "SIGNALX_API_KEY required on gateway for session injection",
      });
    }
    const body = request.body as { password?: unknown } | undefined;
    const pw =
      body !== null &&
      typeof body === "object" &&
      typeof body.password === "string"
        ? body.password
        : "";
    if (!compareGatePassword(pw, bff.browserGatePassword)) {
      return reply.code(401).send({ error: "Unauthorized" });
    }
    const token = mintSessionToken(bff.browserGatePassword, bff.sessionTtlSec);
    reply.header(
      "Set-Cookie",
      cookieHeaderLine(BFF_SESSION_COOKIE, token, {
        maxAgeSec: bff.sessionTtlSec,
        secure: bff.cookieSecure,
      }),
    );
    return reply.send({ ok: true });
  });

  app.post("/auth/session/logout", async (_request, reply) => {
    reply.header(
      "Set-Cookie",
      cookieHeaderLine(BFF_SESSION_COOKIE, "", {
        maxAgeSec: 0,
        secure: bff.cookieSecure,
        clear: true,
      }),
    );
    return reply.send({ ok: true });
  });

  app.get("/health", async (_request, reply) => {
    const gatewayMeta = {
      service: "alphaengine-api-ts",
      layer: "api+agent",
      python_api_base: PYTHON_API_BASE,
    } as const;

    let pythonHealth: Record<string, unknown> | null = null;
    let pythonReachable = false;
    let pythonHealthError: string | undefined;

    const url = `${PYTHON_API_BASE}/health`;
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 8000);
    try {
      const res = await fetchFn(url, { method: "GET", signal: ctrl.signal });
      pythonReachable = true;
      const text = await res.text();
      if (!res.ok) {
        pythonHealthError = `HTTP ${res.status}`;
      } else {
        try {
          const parsed = JSON.parse(text) as unknown;
          if (
            parsed !== null &&
            typeof parsed === "object" &&
            !Array.isArray(parsed)
          ) {
            pythonHealth = parsed as Record<string, unknown>;
          } else {
            pythonHealthError = "invalid_json_shape";
          }
        } catch {
          pythonHealthError = "invalid_json";
        }
      }
    } catch (e) {
      pythonHealthError = e instanceof Error ? e.message : String(e);
    } finally {
      clearTimeout(t);
    }

    const pythonReportsOk =
      pythonHealth !== null && pythonHealth["ok"] !== false;

    const ok =
      pythonReachable &&
      pythonHealthError === undefined &&
      pythonReportsOk;

    const body: Record<string, unknown> = {
      ok,
      gateway_ok: true,
      ...gatewayMeta,
      python_reachable: pythonReachable,
    };
    if (pythonHealthError !== undefined) {
      body.python_health_error = pythonHealthError;
    }
    if (pythonHealth !== null) {
      body.python_health = pythonHealth;
    }
    return reply.send(body);
  });

  app.get("/v1/*", async (request, reply) => {
    return proxyV1ToPython(request, reply, "GET");
  });

  app.post("/v1/*", async (request, reply) => {
    return proxyV1ToPython(request, reply, "POST");
  });

  async function proxyV1ToPython(
    request: FastifyRequest,
    reply: FastifyReply,
    method: "GET" | "POST",
  ): Promise<unknown> {
    const pathWithQuery = request.url.split("#")[0] ?? request.url;
    const target = `${PYTHON_API_BASE}${pathWithQuery}`;
    const headers = buildUpstreamAuthHeaders(request, bff);
    let body: string | undefined;
    if (method === "POST") {
      const b = request.body;
      if (b !== undefined && b !== null) {
        body = typeof b === "string" ? b : JSON.stringify(b);
        headers.set("content-type", "application/json");
      }
    }
    const res = await fetchFn(target, { method, headers, body });
    const text = await res.text();
    const ct = res.headers.get("content-type") ?? "application/json";
    reply.code(res.status);
    reply.header("content-type", ct);
    return reply.send(text);
  }

  app.post("/agent/invoke", async (request, reply) => {
    const target = `${PYTHON_API_BASE}/agent/invoke`;
    const headers = buildUpstreamAuthHeaders(request, bff);
    const b = request.body;
    const body =
      b !== undefined && b !== null
        ? typeof b === "string"
          ? b
          : JSON.stringify(b)
        : undefined;
    if (body !== undefined) {
      headers.set("content-type", "application/json");
    }
    const res = await fetchFn(target, { method: "POST", headers, body });
    const text = await res.text();
    const ct = res.headers.get("content-type") ?? "application/json";
    reply.code(res.status);
    reply.header("content-type", ct);
    return reply.send(text);
  });

  return app;
}
