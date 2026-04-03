/**
 * SignalX TypeScript API + Agent gateway 入口：监听端口。
 */
import { buildApp } from "./app.js";

const PORT = Number(process.env.SIGNALX_TS_API_PORT ?? "3000");
const HOST = process.env.SIGNALX_TS_API_HOST ?? "127.0.0.1";

const app = buildApp();

async function main(): Promise<void> {
  await app.listen({ port: PORT, host: HOST });
  const base = (
    process.env.SIGNALX_PYTHON_API_BASE ?? "http://127.0.0.1:8787"
  ).replace(/\/$/, "");
  app.log.info(
    { PYTHON_API_BASE: base, PORT, HOST },
    "TS gateway up; GET+POST /v1/* and POST /agent/invoke proxied to Python when running"
  );
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
