"""Read-only web console: server-side proxy to AlphaEngine HTTP API v1 (no browser API key)."""
from __future__ import annotations

import html
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

logger = logging.getLogger(__name__)


def pick_backend_api_key() -> str | None:
    """First configured key: SIGNALX_API_KEY, else first entry in SIGNALX_API_KEYS."""
    keys: list[str] = []
    a = (os.environ.get("SIGNALX_API_KEY") or "").strip()
    if a:
        keys.append(a)
    b = (os.environ.get("SIGNALX_API_KEYS") or "").strip()
    if b:
        keys.extend(x.strip() for x in b.split(",") if x.strip())
    return keys[0] if keys else None


def web_api_base() -> str:
    return (os.environ.get("SIGNALX_WEB_API_BASE") or "http://127.0.0.1:8787").rstrip(
        "/"
    )


def _layout(title: str, nav_active: str, body: str) -> str:
    nav = [
        ("overview", "/", "概览"),
        ("scored", "/scored", "评分快照"),
        ("engine", "/engine", "引擎信号"),
        ("announcements", "/announcements", "交易所公告"),
    ]
    nav_html = "".join(
        f'<a class="nav {"active" if k == nav_active else ""}" href="{href}">{label}</a>'
        for k, href, label in nav
    )
    esc_title = html.escape(title)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{esc_title} · AlphaEngine</title>
  <style>
    :root {{ color-scheme: dark; --bg:#0f1419; --fg:#e7e9ea; --muted:#71767b; --line:#38444d;
      --accent:#1d9bf0; }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: ui-sans-serif, system-ui, sans-serif; margin: 0; background: var(--bg);
      color: var(--fg); line-height: 1.5; }}
    header {{ border-bottom: 1px solid var(--line); padding: 12px 20px; display: flex;
      align-items: center; gap: 20px; flex-wrap: wrap; }}
    header h1 {{ margin: 0; font-size: 1.1rem; font-weight: 600; }}
    nav {{ display: flex; gap: 12px; flex-wrap: wrap; }}
    nav a {{ color: var(--muted); text-decoration: none; font-size: 0.92rem; }}
    nav a:hover {{ color: var(--fg); }}
    nav a.active {{ color: var(--accent); }}
    main {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
    .banner {{ padding: 12px 14px; border-radius: 8px; margin-bottom: 16px; border: 1px solid var(--line); }}
    .banner.err {{ border-color: #f4212e; background: rgba(244,33,46,0.08); }}
    .banner.warn {{ border-color: #ffd400; background: rgba(255,212,0,0.06); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line);
      vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 500; }}
    tr:hover td {{ background: rgba(255,255,255,0.03); }}
    code, .mono {{ font-family: ui-monospace, monospace; font-size: 0.85em; }}
    .pagination {{ margin-top: 16px; }}
    .pagination a {{ color: var(--accent); }}
    pre {{ overflow: auto; max-height: 420px; padding: 12px; border-radius: 8px;
      border: 1px solid var(--line); background: #000; font-size: 0.82rem; }}
    a.rowlink {{ color: var(--accent); text-decoration: none; }}
    a.rowlink:hover {{ text-decoration: underline; }}
    .meta {{ color: var(--muted); font-size: 0.85rem; margin-bottom: 8px; }}
  </style>
</head>
<body>
  <header>
    <h1>AlphaEngine 控制台</h1>
    <nav>{nav_html}</nav>
  </header>
  <main>
    {body}
  </main>
</body>
</html>"""


async def fetch_backend(
    client: httpx.AsyncClient,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    with_auth: bool = True,
) -> tuple[int, Any]:
    base = web_api_base()
    url = f"{base}{path}"
    hdrs: dict[str, str] = {}
    if with_auth:
        key = pick_backend_api_key()
        if not key:
            return 503, {"_error": "no_api_key"}
        hdrs["Authorization"] = f"Bearer {key}"
    try:
        r = await client.get(url, params=params or {}, headers=hdrs)
    except httpx.RequestError as e:
        logger.warning("web console backend request failed: %s", e)
        return 502, {"_error": str(e)}
    try:
        data = r.json()
    except json.JSONDecodeError:
        return r.status_code, {"_raw": r.text[:500]}
    return r.status_code, data


@asynccontextmanager
async def _lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(timeout=45.0)
    yield
    await app.state.http.aclose()


def create_web_app() -> FastAPI:
    app = FastAPI(title="AlphaEngine Web", lifespan=_lifespan)

    @app.get("/", response_class=HTMLResponse)
    async def overview(request: Request):
        client: httpx.AsyncClient = request.app.state.http
        h_status, health = await fetch_backend(client, "/health", with_auth=False)
        banner = ""
        if h_status != 200 or not isinstance(health, dict):
            banner = (
                '<div class="banner err">无法连接只读 API（请确认已启动 '
                "<code>uv run alphaengine-api</code> 且 "
                "<code>SIGNALX_WEB_API_BASE</code> 正确）。</div>"
            )
        else:
            ok = health.get("ok")
            svc = html.escape(str(health.get("service", "")))
            banner = (
                f'<div class="banner">API /health: <code>{h_status}</code> · '
                f"service=<code>{svc}</code> · ok=<code>{html.escape(str(ok))}</code></div>"
            )
        if not pick_backend_api_key():
            banner += (
                '<div class="banner warn">未配置 <code>SIGNALX_API_KEY</code> / '
                "<code>SIGNALX_API_KEYS</code>，列表页将无法拉取数据（仅 health 可读）。</div>"
            )
        api_base_esc = html.escape(web_api_base())
        body = (
            banner
            + f'<p class="meta">后端 API 基址：<code>{api_base_esc}</code>（'
            "<code>SIGNALX_WEB_API_BASE</code>）</p>"
            + "<p>本控制台在<strong>服务端</strong>携带密钥请求 v1 API，浏览器不暴露密钥。"
            "默认仅监听本机，请勿在未鉴权环境下暴露到公网。</p>"
        )
        return HTMLResponse(_layout("概览", "overview", body))

    @app.get("/scored", response_class=HTMLResponse)
    async def scored_list(request: Request, after_id: int = 0, limit: int = 40):
        client: httpx.AsyncClient = request.app.state.http
        if not pick_backend_api_key():
            body = (
                '<div class="banner err">未配置 API 密钥，无法请求 '
                "<code>/v1/scored_signals</code>。</div>"
            )
            return HTMLResponse(_layout("评分快照", "scored", body), status_code=503)
        lim = max(1, min(200, limit))
        status, data = await fetch_backend(
            client,
            "/v1/scored_signals",
            params={"after_id": after_id, "limit": lim},
        )
        if status != 200 or not isinstance(data, dict):
            dump = (
                json.dumps(data, ensure_ascii=False, indent=2) if data is not None else ""
            )
            body = (
                f'<div class="banner err">拉取失败 HTTP {status}</div>'
                f"<pre>{html.escape(dump)}</pre>"
            )
            return HTMLResponse(_layout("评分快照", "scored", body), status_code=502)
        items = data.get("items") or []
        rows = []
        for it in items:
            rid = it.get("id")
            sym = html.escape(str(it.get("symbol") or ""))
            ch = html.escape(str(it.get("chain") or ""))
            tier = html.escape(str(it.get("tier") or ""))
            ts = html.escape(str(it.get("scored_at") or ""))
            addr = str(it.get("token_address") or "")
            addr_disp = html.escape(addr[:18] + ("…" if len(addr) > 18 else ""))
            rows.append(
                f"<tr><td>{rid}</td><td><a class='rowlink' href='/scored/{rid}'>{sym}</a></td>"
                f"<td class='mono'>{ch}</td>"
                f"<td class='mono' title='{html.escape(addr)}'>{addr_disp}</td>"
                f"<td>{tier}</td><td>{it.get('total_score')}</td><td>{ts}</td></tr>"
            )
        thead = (
            "<tr><th>ID</th><th>Symbol</th><th>Chain</th><th>Token</th>"
            "<th>Tier</th><th>总分</th><th>scored_at</th></tr>"
        )
        table = (
            "<table><thead>"
            + thead
            + "</thead><tbody>"
            + "".join(rows)
            + "</tbody></table>"
        )
        next_link = ""
        if len(items) == lim:
            last = items[-1].get("id")
            if last is not None:
                next_link = (
                    f'<p class="pagination">'
                    f'<a href="/scored?after_id={int(last)}&limit={lim}">下一页 →</a></p>'
                )
        body = (
            f"<p class='meta'>游标 after_id={after_id}，每页 {lim} 条</p>" + table + next_link
        )
        return HTMLResponse(_layout("评分快照", "scored", body))

    @app.get("/scored/{scored_signal_id}", response_class=HTMLResponse)
    async def scored_detail(request: Request, scored_signal_id: int):
        client: httpx.AsyncClient = request.app.state.http
        if not pick_backend_api_key():
            body = '<div class="banner err">未配置 API 密钥。</div>'
            return HTMLResponse(_layout("快照详情", "scored", body), status_code=503)
        status, data = await fetch_backend(
            client,
            "/v1/scored_signals",
            params={"scored_signal_id": scored_signal_id},
        )
        if status == 404:
            b = (
                '<div class="banner err">无此快照 ID。</div>'
                '<p><a class="rowlink" href="/scored">← 返回列表</a></p>'
            )
            return HTMLResponse(_layout("未找到", "scored", b), status_code=404)
        if status != 200 or not isinstance(data, dict) or "item" not in data:
            dump = json.dumps(data, ensure_ascii=False, indent=2)
            body = (
                f'<div class="banner err">拉取失败 HTTP {status}</div>'
                f"<pre>{html.escape(dump)}</pre>"
            )
            return HTMLResponse(_layout("快照详情", "scored", body), status_code=502)
        it = data["item"]
        cj = it.get("chain_signal_json")
        xj = it.get("x_signal_json")
        pre_parts: list[str] = []
        for label, raw in (
            ("chain_signal_json", cj),
            ("x_signal_json", xj),
        ):
            if raw:
                try:
                    if isinstance(raw, str):
                        obj = json.loads(raw)
                    else:
                        obj = raw
                    pretty = json.dumps(obj, ensure_ascii=False, indent=2)
                except json.JSONDecodeError:
                    pretty = str(raw)
                pre_parts.append(f"<h3>{label}</h3><pre>{html.escape(pretty)}</pre>")
        summary_rows = []
        for key in (
            "id",
            "symbol",
            "chain",
            "token_address",
            "tier",
            "total_score",
            "chain_score",
            "x_score",
            "exchange_score",
            "dex_url",
            "scored_at",
            "created_at",
        ):
            if key in it:
                v = it[key]
                summary_rows.append(
                    "<tr><th>"
                    + html.escape(key)
                    + "</th><td class='mono'>"
                    + html.escape(str(v))
                    + "</td></tr>"
                )
        summary = "<table>" + "".join(summary_rows) + "</table>"
        back = '<p><a class="rowlink" href="/scored">← 返回列表</a></p>'
        body = back + summary + "".join(pre_parts)
        return HTMLResponse(_layout(f"快照 #{scored_signal_id}", "scored", body))

    @app.get("/engine", response_class=HTMLResponse)
    async def engine_list(request: Request, after_id: int = 0, limit: int = 40):
        client: httpx.AsyncClient = request.app.state.http
        if not pick_backend_api_key():
            body = (
                '<div class="banner err">未配置 API 密钥，无法请求 '
                "<code>/v1/engine_signals</code>。</div>"
            )
            return HTMLResponse(_layout("引擎信号", "engine", body), status_code=503)
        lim = max(1, min(200, limit))
        status, data = await fetch_backend(
            client,
            "/v1/engine_signals",
            params={"after_id": after_id, "limit": lim},
        )
        if status != 200 or not isinstance(data, dict):
            dump = (
                json.dumps(data, ensure_ascii=False, indent=2) if data is not None else ""
            )
            body = (
                f'<div class="banner err">拉取失败 HTTP {status}</div>'
                f"<pre>{html.escape(dump)}</pre>"
            )
            return HTMLResponse(_layout("引擎信号", "engine", body), status_code=502)
        items = data.get("items") or []
        rows = []
        for it in items:
            rid = it.get("id")
            kind = html.escape(str(it.get("kind") or ""))
            sev = html.escape(str(it.get("severity_tier") or ""))
            score = it.get("score")
            mk = str(it.get("merge_key") or "")
            mk_disp = html.escape(mk[:36] + ("…" if len(mk) > 36 else ""))
            ts = html.escape(str(it.get("created_at") or ""))
            rows.append(
                f"<tr><td>{rid}</td><td><a class='rowlink' href='/engine/{rid}'>{kind}</a></td>"
                f"<td>{sev}</td><td>{score}</td>"
                f"<td class='mono' title='{html.escape(mk)}'>{mk_disp}</td><td>{ts}</td></tr>"
            )
        thead = (
            "<tr><th>ID</th><th>Kind</th><th>档</th><th>Score</th>"
            "<th>merge_key</th><th>created_at</th></tr>"
        )
        table = (
            "<table><thead>"
            + thead
            + "</thead><tbody>"
            + "".join(rows)
            + "</tbody></table>"
        )
        next_link = ""
        if len(items) == lim:
            last = items[-1].get("id")
            if last is not None:
                next_link = (
                    f'<p class="pagination">'
                    f'<a href="/engine?after_id={int(last)}&limit={lim}">下一页 →</a></p>'
                )
        hint = (
            f"<p class='meta'>游标 after_id={after_id}，每页 {lim} 条；含 "
            "<code>EXCHANGE_*</code>、<code>FUSED_LISTING_ONCHAIN</code> 等。</p>"
        )
        body = hint + table + next_link
        return HTMLResponse(_layout("引擎信号", "engine", body))

    @app.get("/engine/{engine_signal_id}", response_class=HTMLResponse)
    async def engine_detail(request: Request, engine_signal_id: int):
        client: httpx.AsyncClient = request.app.state.http
        if not pick_backend_api_key():
            body = '<div class="banner err">未配置 API 密钥。</div>'
            return HTMLResponse(_layout("引擎详情", "engine", body), status_code=503)
        status, data = await fetch_backend(
            client,
            "/v1/engine_signals",
            params={"engine_signal_id": engine_signal_id},
        )
        if status == 404:
            b = (
                '<div class="banner err">无此引擎信号 ID。</div>'
                '<p><a class="rowlink" href="/engine">← 返回列表</a></p>'
            )
            return HTMLResponse(_layout("未找到", "engine", b), status_code=404)
        if status != 200 or not isinstance(data, dict) or "item" not in data:
            dump = json.dumps(data, ensure_ascii=False, indent=2)
            body = (
                f'<div class="banner err">拉取失败 HTTP {status}</div>'
                f"<pre>{html.escape(dump)}</pre>"
            )
            return HTMLResponse(_layout("引擎详情", "engine", body), status_code=502)
        it = data["item"]
        pre_parts: list[str] = []
        for label in ("subject_json", "evidence_json", "features_json"):
            raw = it.get(label)
            if not raw:
                continue
            try:
                if isinstance(raw, str):
                    obj = json.loads(raw)
                else:
                    obj = raw
                pretty = json.dumps(obj, ensure_ascii=False, indent=2)
            except json.JSONDecodeError:
                pretty = str(raw)
            pre_parts.append(f"<h3>{label}</h3><pre>{html.escape(pretty)}</pre>")
        summary_rows = []
        for key in (
            "id",
            "signal_key",
            "kind",
            "merge_key",
            "severity_tier",
            "score",
            "schema_version",
            "announcement_id",
            "exchange_signal_id",
            "url",
            "created_at",
        ):
            if key in it and it[key] is not None:
                v = it[key]
                summary_rows.append(
                    "<tr><th>"
                    + html.escape(key)
                    + "</th><td class='mono'>"
                    + html.escape(str(v))
                    + "</td></tr>"
                )
        summary = "<table>" + "".join(summary_rows) + "</table>"
        back = '<p><a class="rowlink" href="/engine">← 返回列表</a></p>'
        body = back + summary + "".join(pre_parts)
        return HTMLResponse(_layout(f"引擎 #{engine_signal_id}", "engine", body))

    @app.get("/announcements", response_class=HTMLResponse)
    async def ann_list(request: Request, after_id: int = 0, limit: int = 40):
        client: httpx.AsyncClient = request.app.state.http
        if not pick_backend_api_key():
            body = '<div class="banner err">未配置 API 密钥。</div>'
            return HTMLResponse(
                _layout("交易所公告", "announcements", body),
                status_code=503,
            )
        lim = max(1, min(200, limit))
        status, data = await fetch_backend(
            client,
            "/v1/announcements",
            params={"after_id": after_id, "limit": lim},
        )
        if status != 200 or not isinstance(data, dict):
            body = f'<div class="banner err">拉取失败 HTTP {status}</div>'
            return HTMLResponse(_layout("交易所公告", "announcements", body), status_code=502)
        items = data.get("items") or []
        rows = []
        for it in items:
            ex = html.escape(str(it.get("exchange") or ""))
            et = html.escape(str(it.get("event_type") or ""))
            sym = html.escape(str(it.get("symbol") or it.get("token") or ""))
            url = str(it.get("url") or "")
            url_disp = html.escape(url[:48] + ("…" if len(url) > 48 else ""))
            title = html.escape(str(it.get("raw_title") or "")[:120])
            href = html.escape(url, quote=True)
            rows.append(
                f"<tr><td>{it.get('id')}</td><td>{ex}</td><td>{et}</td><td>{sym}</td>"
                f"<td>{title}</td><td class='mono'>"
                f'<a class="rowlink" href="{href}" target="_blank" rel="noopener">'
                f"{url_disp}</a></td></tr>"
            )
        thead = (
            "<tr><th>ID</th><th>Exchange</th><th>Type</th><th>Symbol</th>"
            "<th>Title</th><th>URL</th></tr>"
        )
        table = (
            "<table><thead>"
            + thead
            + "</thead><tbody>"
            + "".join(rows)
            + "</tbody></table>"
        )
        next_link = ""
        if len(items) == lim:
            last = items[-1].get("id")
            if last is not None:
                next_link = (
                    f'<p class="pagination">'
                    f'<a href="/announcements?after_id={int(last)}&limit={lim}">下一页 →</a></p>'
                )
        body = f"<p class='meta'>游标 after_id={after_id}</p>" + table + next_link
        return HTMLResponse(_layout("交易所公告", "announcements", body))

    return app


def main() -> None:
    import uvicorn
    from pathlib import Path

    from dotenv import load_dotenv

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    here = Path(__file__).resolve().parent
    for _ in range(10):
        if (here / "pyproject.toml").is_file():
            load_dotenv(here / ".env")
            break
        if here.parent == here:
            break
        here = here.parent
    load_dotenv()

    host = (os.environ.get("SIGNALX_WEB_HOST") or "127.0.0.1").strip()
    port = int(os.environ.get("SIGNALX_WEB_PORT", "8788") or "8788")
    logger.info(
        "AlphaEngine web console on http://%s:%s (proxy -> %s)",
        host,
        port,
        web_api_base(),
    )
    uvicorn.run(create_web_app(), host=host, port=port)
