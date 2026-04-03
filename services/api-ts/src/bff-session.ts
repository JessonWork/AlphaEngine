/**
 * G-02：浏览器经 Cookie 会话访问 BFF；网关向 Python 注入 X-API-Key（密钥仅在服务端）。
 */
import { createHash, createHmac, timingSafeEqual } from "node:crypto";
export const BFF_SESSION_COOKIE = "alphaengine_bff_session";

export type BffEnv = {
  /** 与 Python 相同的只读秘钥，仅驻留 TS 进程；浏览器 Cookie 不携带此值 */
  serverApiKey: string;
  /** 浏览器登录口令（运营通过安全渠道分发，≠ SIGNALX_API_KEY）；未设置则关闭本机制 */
  browserGatePassword: string;
  sessionTtlSec: number;
  cookieSecure: boolean;
  corsOrigin: string;
};

const SIGNING_VERSION = "alphaengine-bff-cookie-signing-v1";

export function readBffEnv(): BffEnv {
  const serverApiKey = (
    process.env.SIGNALX_API_KEY ??
    process.env.ALPHAENGINE_API_KEY ??
    ""
  ).trim();
  const browserGatePassword = (
    process.env.SIGNALX_TS_BROWSER_GATE_PASSWORD ?? ""
  ).trim();
  let sessionTtlSec = 86_400;
  const ttlRaw = (process.env.SIGNALX_TS_SESSION_TTL_SECONDS ?? "").trim();
  if (ttlRaw) {
    const n = Number(ttlRaw);
    if (Number.isFinite(n) && n > 60 && n <= 86400 * 14) {
      sessionTtlSec = Math.floor(n);
    }
  }
  const cookieSecure =
    (process.env.SIGNALX_TS_COOKIE_SECURE ?? "").trim().toLowerCase() ===
      "1" ||
    (process.env.SIGNALX_TS_COOKIE_SECURE ?? "").trim().toLowerCase() ===
      "true";
  const corsOrigin = (process.env.SIGNALX_TS_CORS_ORIGIN ?? "").trim();

  return {
    serverApiKey,
    browserGatePassword,
    sessionTtlSec,
    cookieSecure,
    corsOrigin,
  };
}

function signingKeyFromGatePassword(gatePassword: string): Buffer {
  return createHmac("sha256", SIGNING_VERSION).update(gatePassword).digest();
}

export function mintSessionToken(
  gatePassword: string,
  ttlSec: number,
): string {
  const key = signingKeyFromGatePassword(gatePassword);
  const exp = Date.now() + ttlSec * 1000;
  const payload = String(exp);
  const sig = createHmac("sha256", key).update(payload).digest("base64url");
  const expB64 = Buffer.from(payload, "utf8").toString("base64url");
  return `${expB64}.${sig}`;
}

export function verifySessionToken(
  gatePassword: string,
  token: string,
): boolean {
  const key = signingKeyFromGatePassword(gatePassword);
  const i = token.indexOf(".");
  if (i <= 0) return false;
  const expB64 = token.slice(0, i);
  const wantSig = token.slice(i + 1);
  let expStr: string;
  try {
    expStr = Buffer.from(expB64, "base64url").toString("utf8");
  } catch {
    return false;
  }
  const exp = Number(expStr);
  if (!Number.isFinite(exp) || Date.now() > exp) return false;
  const payload = String(exp);
  const gotSig = createHmac("sha256", key).update(payload).digest("base64url");
  if (gotSig.length !== wantSig.length) return false;
  try {
    return timingSafeEqual(Buffer.from(gotSig), Buffer.from(wantSig));
  } catch {
    return false;
  }
}

export function compareGatePassword(
  presented: string,
  expected: string,
): boolean {
  const a = createHash("sha256").update(presented, "utf8").digest();
  const b = createHash("sha256").update(expected, "utf8").digest();
  return timingSafeEqual(a, b);
}

export function parseCookieHeader(header: string | undefined): Map<string, string> {
  const m = new Map<string, string>();
  if (!header) return m;
  for (const part of header.split(";")) {
    const eq = part.indexOf("=");
    if (eq <= 0) continue;
    const k = part.slice(0, eq).trim();
    const v = part.slice(eq + 1).trim();
    if (k) m.set(k, decodeURIComponent(v));
  }
  return m;
}

export function cookieHeaderLine(
  name: string,
  value: string,
  opts: { maxAgeSec: number; secure: boolean; clear?: boolean },
): string {
  if (opts.clear) {
    return `${name}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`;
  }
  const tail = opts.secure ? "; Secure" : "";
  return `${name}=${encodeURIComponent(value)}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${opts.maxAgeSec}${tail}`;
}
