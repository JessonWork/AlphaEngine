/**
 * `package.json` · `exports` 与构建产物一致（002 Webhook 子路径可解析）。
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const _dir = dirname(fileURLToPath(import.meta.url));
const PKG_ROOT = join(_dir, "..");

test("exports ./webhook-outbound points at dist bundle", () => {
  const pkg = JSON.parse(
    readFileSync(join(PKG_ROOT, "package.json"), "utf8"),
  ) as {
    exports?: Record<string, { import?: string; types?: string }>;
  };
  const sub = pkg.exports?.["./webhook-outbound"];
  assert.ok(sub, "exports[\"./webhook-outbound\"] 须存在");
  assert.equal(sub.import, "./dist/webhook-outbound.js");
  assert.equal(sub.types, "./dist/webhook-outbound.d.ts");
});
