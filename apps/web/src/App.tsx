import { useCallback, useEffect, useMemo, useState } from "react";

/** `VITE_DEV_PROXY_API=1`：`npm run dev` 下同源请求，由 Vite 转发到 TS 网关（见 vite.config proxy）。 */
const DEV_PROXY_API =
  (import.meta.env.VITE_DEV_PROXY_API ?? "").trim().toLowerCase() === "1";
const API_BASE = (
  DEV_PROXY_API ? "" : import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:3000"
).replace(/\/$/, "");
/** 仅本地 PoC：经 TS 转发至 Python；生产设 `VITE_USE_BFF_SESSION=1` 并用 Cookie，勿把 `SIGNALX_API_KEY` 打进包。 */
const API_KEY = (
  import.meta.env.VITE_ALPHAENGINE_API_KEY ??
  import.meta.env.VITE_SIGNALX_API_KEY ??
  ""
).trim();

/** G-02：浏览器仅用 HttpOnly Cookie，由 TS 网关注入上游 Key（须网关配 `SIGNALX_TS_BROWSER_GATE_PASSWORD` + CORS）。 */
const USE_BFF_SESSION =
  (import.meta.env.VITE_USE_BFF_SESSION ?? "").trim() === "1";

function apiAuthFetchInit(): RequestInit {
  return USE_BFF_SESSION ? { credentials: "include" } : {};
}

function apiKeyHeaders(): Record<string, string> {
  if (API_KEY.length === 0) return {};
  return { "X-API-Key": API_KEY };
}

type HealthTs = {
  ok?: boolean;
  /** TS 网关已返回本 JSON（与全栈 `ok` 区分） */
  gateway_ok?: boolean;
  service?: string;
  python_api_base?: string;
  layer?: string;
  python_reachable?: boolean;
  python_health_error?: string;
  /** 上游 Python /health 全量（含 db_ok、source_health、pipeline_*_round 等） */
  python_health?: Record<string, unknown>;
};

function pipelineRoundOneLine(round: unknown): string {
  if (round == null || typeof round !== "object") {
    return "—";
  }
  const r = round as Record<string, unknown>;
  const kind = r.kind;
  const fin = r.finished_at;
  const src = r.sources;
  const trunc = r.truncated === true ? "·truncated" : "";
  let n = 0;
  if (src && typeof src === "object" && !Array.isArray(src)) {
    n = Object.keys(src as Record<string, unknown>).length;
  } else if (Array.isArray(r.sources_keys)) {
    n = r.sources_keys.length;
  }
  return `${String(kind ?? "?")} @ ${String(fin ?? "?")} · ${n} src ${trunc}`.trim();
}

function executionPathFromRound(r: unknown): Record<string, unknown> | undefined {
  if (r == null || typeof r !== "object" || Array.isArray(r)) {
    return undefined;
  }
  const ep = (r as Record<string, unknown>).execution_path;
  if (ep && typeof ep === "object" && !Array.isArray(ep)) {
    return ep as Record<string, unknown>;
  }
  return undefined;
}

/** 与 Python ``/health`` 对齐：根级或管道快照内嵌的 ``execution_path``。 */
function pickExecutionPath(
  ph: Record<string, unknown> | undefined,
): Record<string, unknown> | undefined {
  if (!ph) {
    return undefined;
  }
  const top = ph.execution_path;
  if (top && typeof top === "object" && !Array.isArray(top)) {
    return top as Record<string, unknown>;
  }
  const ex = executionPathFromRound(ph.pipeline_exchange_round);
  if (ex) {
    return ex;
  }
  return executionPathFromRound(ph.pipeline_chain_round);
}

function formatExecutionPathBanner(ep: Record<string, unknown>): string {
  const mode = String(ep.mode ?? "—");
  const liveOk = ep.live_orders_allowed === true;
  const auto = ep.auto_submit_from_pipeline === true;
  const api = String(ep.intent_api_path ?? "/v1/execution/intents");
  return `M-EXE：管道自动报单=${auto ? "是（异常）" : "否"} · 允许实盘=${liveOk ? "是" : "否"} · SIGNALX_EXECUTION_MODE=${mode} · 半自动 INTENT ${api}`;
}

type SourceHealthRow = {
  name: string;
  lastOk: string;
  lastRun: string;
  items: string;
  lastNew: string;
  fails: string;
  backoff: string;
  err: string;
};

function sourceHealthTableRows(raw: unknown): SourceHealthRow[] {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return [];
  }
  const rows: SourceHealthRow[] = [];
  for (const [name, entry] of Object.entries(raw as Record<string, unknown>)) {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
      continue;
    }
    const e = entry as Record<string, unknown>;
    const cell = (k: string) =>
      e[k] != null && String(e[k]).length > 0 ? String(e[k]) : "—";
    const errRaw = e.last_error != null ? String(e.last_error) : "";
    rows.push({
      name,
      lastOk: cell("last_ok_at"),
      lastRun: cell("last_run_at"),
      items: cell("last_items"),
      lastNew: cell("last_new"),
      fails: cell("consecutive_failures"),
      backoff: cell("backoff_until"),
      err:
        errRaw.length > 0
          ? `${errRaw.slice(0, 96)}${errRaw.length > 96 ? "…" : ""}`
          : "—",
    });
  }
  return rows.sort((a, b) => a.name.localeCompare(b.name));
}

function SourceHealthInlineTable(props: { raw: unknown }) {
  const rows = sourceHealthTableRows(props.raw);
  if (rows.length === 0) {
    return null;
  }
  return (
    <div
      className="health-sources-wrap"
      style={{ marginTop: "0.45rem" }}
    >
      <p className="meta" style={{ margin: "0 0 0.35rem 0" }}>
        上游 <code>source_health</code>（各抓取源滚动状态）
      </p>
      <div style={{ overflowX: "auto" }}>
        <table className="health-sources-table">
          <thead>
            <tr>
              <th scope="col">源</th>
              <th scope="col">last_ok_at</th>
              <th scope="col">last_run_at</th>
              <th scope="col">items</th>
              <th scope="col">new</th>
              <th scope="col">fail#</th>
              <th scope="col">backoff</th>
              <th scope="col">last_error</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.name}>
                <td>
                  <code>{r.name}</code>
                </td>
                <td>{r.lastOk}</td>
                <td>{r.lastRun}</td>
                <td>{r.items}</td>
                <td>{r.lastNew}</td>
                <td>{r.fails}</td>
                <td>{r.backoff}</td>
                <td title={r.err !== "—" ? r.err : undefined}>{r.err}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

type V1Signals = {
  schema_version?: number;
  items?: UnifiedItem[];
};

type AgentToolName =
  | "search_signals"
  | "list_feature_definitions"
  | "submit_backtest";

function surfaceTypePresentation(t: string | undefined): {
  label: string;
  hint: string;
} {
  const v = (t ?? "").toLowerCase();
  if (v === "flow") {
    return {
      label: "Flow",
      hint: "链上态势（持续评分流 · scored）",
    };
  }
  if (v === "event") {
    return {
      label: "Event",
      hint: "交易所事件（离散公告/引擎 · engine）",
    };
  }
  return { label: t && t.length > 0 ? t : "?", hint: "未知 surface_type" };
}

type IntelligenceSummary = {
  intelligence_assessment_id?: number;
  source_agreement?: string;
  confidence?: number;
  public_assessment_id?: string | null;
  assessment_kind?: string;
  subject_type?: string;
  fact_refs?: string[];
};

type UnifiedItem = {
  signal_ref?: string;
  signal_id?: string;
  surface_type?: string;
  feed?: string;
  chain?: string | null;
  symbol?: string | null;
  tier?: string | null;
  kind?: string | null;
  title?: string;
  evidence?: { url?: string; kind?: string }[];
  row_id?: number;
  source_table?: string;
  valid_from?: string | null;
  valid_to?: string | null;
  /** 002：情报评估子集（若后端关联 intelligence_assessment_id） */
  intelligence_summary?: IntelligenceSummary | null;
};

function detailSourceFromRow(row: UnifiedItem): "scored" | "engine" | null {
  if (row.source_table === "scored_signals") return "scored";
  if (row.source_table === "engine_signals") return "engine";
  return null;
}

type ExecutionIntentItem = {
  intent_id?: number;
  user_id?: string;
  exchange?: string;
  symbol?: string;
  side?: string;
  quantity?: string;
  state?: string;
  confirmed_at?: string | null;
  dry_run_submit?: Record<string, unknown> | null;
  created_at?: string | null;
};

type V1IntentList = { schema_version?: number; items?: ExecutionIntentItem[] };

type StrategyApiRow = {
  strategy_id?: string;
  version?: number;
  status?: string;
  position_size?: string;
  created_at?: string | null;
};

type BacktestApiRow = {
  id?: number;
  strategy_id?: string;
  strategy_version?: number;
  status?: string;
  feature_manifest_hash?: string;
  created_at?: string | null;
  finished_at?: string | null;
};

type V1StrategyList = { items?: StrategyApiRow[] };
type V1BacktestList = { items?: BacktestApiRow[] };

/** F-02：从单条详情 JSON 抽出 PRD §5 可读块（features / provenance 等）。 */
function SignalDetailContractExtras(props: { detailText: string }) {
  let obj: Record<string, unknown>;
  try {
    obj = JSON.parse(props.detailText) as Record<string, unknown>;
  } catch {
    return null;
  }
  const featsRaw = obj.features;
  const prov = obj.provenance;
  const sigId = obj.signal_id;
  const conf = obj.confidence;
  const ctype = obj.type;
  const horizon = obj.horizon;
  const feats = Array.isArray(featsRaw) ? featsRaw : [];
  const provObj =
    prov && typeof prov === "object" && !Array.isArray(prov) ? prov : null;
  const intelRaw = obj.intelligence_summary;
  const intel =
    intelRaw && typeof intelRaw === "object" && !Array.isArray(intelRaw)
      ? (intelRaw as Record<string, unknown>)
      : null;
  if (
    feats.length === 0 &&
    !provObj &&
    !intel &&
    typeof sigId !== "string" &&
    typeof conf !== "number" &&
    typeof ctype !== "string"
  ) {
    return null;
  }
  return (
    <div
      className="detail-panel"
      style={{ marginBottom: "0.5rem", background: "var(--panel2, #f6f7f9)" }}
    >
      {intel ? (
        <div style={{ marginBottom: "0.5rem" }}>
          <p className="meta" style={{ margin: "0 0 0.2rem 0" }}>
            <strong>情报摘要</strong>（<code>intelligence_summary</code> · 002）
          </p>
          <ul className="meta" style={{ margin: "0.25rem 0", paddingLeft: "1.1rem" }}>
            <li>
              <code>source_agreement</code>：{String(intel.source_agreement ?? "—")}
            </li>
            <li>
              <code>confidence</code>：
              {typeof intel.confidence === "number"
                ? intel.confidence.toFixed(4)
                : "—"}
            </li>
            {typeof intel.intelligence_assessment_id === "number" ? (
              <li>
                <code>intelligence_assessment_id</code>：{intel.intelligence_assessment_id}
              </li>
            ) : null}
            {typeof intel.assessment_kind === "string" && intel.assessment_kind ? (
              <li>
                <code>assessment_kind</code>：{intel.assessment_kind}
              </li>
            ) : null}
          </ul>
        </div>
      ) : null}
      <p className="meta">
        <strong>PRD §5 摘要</strong>（<code>features</code> / <code>provenance</code> 等）
      </p>
      <ul className="meta" style={{ margin: "0.25rem 0", paddingLeft: "1.1rem" }}>
        {typeof sigId === "string" && sigId.length > 0 ? (
          <li>
            <code>signal_id</code>：{sigId}
          </li>
        ) : null}
        {typeof ctype === "string" ? (
          <li>
            <code>type</code>：{ctype}
          </li>
        ) : null}
        {typeof conf === "number" ? (
          <li>
            <code>confidence</code>：{conf.toFixed(4)}
          </li>
        ) : null}
        {typeof horizon === "string" && horizon.length > 0 ? (
          <li>
            <code>horizon</code>：{horizon}
          </li>
        ) : null}
      </ul>
      {feats.length > 0 ? (
        <div style={{ marginTop: "0.35rem" }}>
          <p className="meta" style={{ margin: "0 0 0.2rem 0" }}>
            <strong>features</strong>（{feats.length}）
          </p>
          <ul style={{ margin: 0, paddingLeft: "1.1rem", fontSize: "0.88rem" }}>
            {feats.slice(0, 12).map((f, i) => {
              const e = f as Record<string, unknown>;
              return (
                <li key={i}>
                  {String(e.name ?? "?")} · v{String(e.version ?? "?")} →{" "}
                  <code>{JSON.stringify(e.value).slice(0, 120)}</code>
                </li>
              );
            })}
          </ul>
          {feats.length > 12 ? (
            <p className="meta">… 余 {feats.length - 12} 条见完整 JSON</p>
          ) : null}
        </div>
      ) : null}
      {provObj ? (
        <div style={{ marginTop: "0.35rem" }}>
          <p className="meta" style={{ margin: "0 0 0.2rem 0" }}>
            <strong>provenance</strong>
          </p>
          <pre className="detail-pre" style={{ fontSize: "0.82rem" }}>
            {JSON.stringify(provObj, null, 2)}
          </pre>
        </div>
      ) : null}
    </div>
  );
}

type AgentPanelMode = "stub" | "chat";

function AgentPanel(props: {
  apiBase: string;
  apiKey: string;
  withCredentials: boolean;
}) {
  const { apiBase, apiKey, withCredentials } = props;
  const [panelMode, setPanelMode] = useState<AgentPanelMode>("stub");
  const [tool, setTool] = useState<AgentToolName>("search_signals");
  const [lim, setLim] = useState("20");
  const [feed, setFeed] = useState<"all" | "chain" | "exchange">("all");
  const [chain, setChain] = useState("");
  const [strategyId, setStrategyId] = useState("");
  const [strategyVer, setStrategyVer] = useState("1");
  const [manifestHash, setManifestHash] = useState("0000000000000000");
  const [chatMessages, setChatMessages] = useState<{ role: string; content: string }[]>(
    [],
  );
  const [chatInput, setChatInput] = useState("");
  const [chatLocale, setChatLocale] = useState<"en" | "zh">("zh");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [out, setOut] = useState<string | null>(null);

  const buildBody = useCallback((): { tool: string; arguments: Record<string, unknown> } => {
    if (tool === "search_signals") {
      let limit = parseInt(lim, 10);
      if (Number.isNaN(limit)) limit = 20;
      const args: Record<string, unknown> = {
        limit,
        feed,
      };
      const c = chain.trim();
      if (c) args.chain = c;
      return { tool, arguments: args };
    }
    if (tool === "list_feature_definitions") {
      return { tool, arguments: {} };
    }
    return {
      tool: "submit_backtest",
      arguments: {
        strategy_id: strategyId.trim(),
        strategy_version: parseInt(strategyVer, 10) || 1,
        feature_manifest_hash: manifestHash.trim(),
      },
    };
  }, [
    tool,
    lim,
    feed,
    chain,
    strategyId,
    strategyVer,
    manifestHash,
  ]);

  const sendStub = useCallback(async () => {
    setErr(null);
    setOut(null);
    setBusy(true);
    try {
      const body = { mode: "stub" as const, ...buildBody() };
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
      };
      if (apiKey) headers["X-API-Key"] = apiKey;
      const r = await fetch(`${apiBase}/agent/invoke`, {
        method: "POST",
        ...(withCredentials ? { credentials: "include" as const } : {}),
        headers,
        body: JSON.stringify(body),
      });
      const j = (await r.json()) as unknown;
      if (!r.ok) {
        throw new Error(`HTTP ${r.status} ${JSON.stringify(j).slice(0, 400)}`);
      }
      setOut(JSON.stringify(j, null, 2));
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }, [apiBase, apiKey, buildBody, withCredentials]);

  const sendChat = useCallback(async () => {
    const text = chatInput.trim();
    if (!text) return;
    setErr(null);
    setOut(null);
    setBusy(true);
    const nextMsgs = [...chatMessages, { role: "user", content: text }];
    setChatMessages(nextMsgs);
    setChatInput("");
    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
      };
      if (apiKey) headers["X-API-Key"] = apiKey;
      const r = await fetch(`${apiBase}/agent/invoke`, {
        method: "POST",
        ...(withCredentials ? { credentials: "include" as const } : {}),
        headers,
        body: JSON.stringify({
          mode: "chat",
          messages: nextMsgs,
          locale: chatLocale,
        }),
      });
      const j = (await r.json()) as {
        assistant?: { role?: string; content?: string };
        audit?: { agent_turn_id?: string };
      };
      if (!r.ok) {
        setChatMessages((prev) => (prev.length > 0 ? prev.slice(0, -1) : prev));
        throw new Error(`HTTP ${r.status} ${JSON.stringify(j).slice(0, 400)}`);
      }
      const ac = j.assistant?.content;
      if (typeof ac === "string" && ac.length > 0) {
        setChatMessages([...nextMsgs, { role: "assistant", content: ac }]);
      }
      setOut(JSON.stringify(j, null, 2));
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }, [apiBase, apiKey, chatInput, chatLocale, chatMessages, withCredentials]);

  return (
    <div className="agent-panel">
      <p className="meta">
        <code>POST /agent/invoke</code> · 经 TS 透传 Python；<strong>stub</strong> 单工具调试；{" "}
        <strong>chat</strong> 为多轮平台 Harness（服务端需 <code>OPENAI_API_KEY</code>，符合 P-7
        工具白名单）。
      </p>
      <div className="agent-form agent-mode-row">
        <label className="agent-field">
          <span>模式</span>
          <select
            value={panelMode}
            onChange={(e) => {
              setPanelMode(e.target.value as AgentPanelMode);
              setErr(null);
            }}
          >
            <option value="stub">stub（单工具）</option>
            <option value="chat">chat（多轮）</option>
          </select>
        </label>
      </div>

      {panelMode === "chat" ? (
        <div className="agent-chat">
          <div className="agent-form">
            <label className="agent-field">
              <span>locale</span>
              <select
                value={chatLocale}
                onChange={(e) => setChatLocale(e.target.value as "en" | "zh")}
              >
                <option value="zh">zh</option>
                <option value="en">en</option>
              </select>
            </label>
            <button
              type="button"
              className="btn btn-ghost"
              disabled={busy}
              onClick={() => {
                setChatMessages([]);
                setOut(null);
                setErr(null);
              }}
            >
              清空会话
            </button>
          </div>
          <ul className="agent-chat-transcript">
            {chatMessages.map((m, i) => (
              <li
                key={`${i}-${m.role}-${String(m.content).slice(0, 24)}`}
                className={`agent-chat-turn agent-chat-${m.role}`}
              >
                <strong>{m.role}</strong>
                <pre className="agent-chat-bubble">{m.content}</pre>
              </li>
            ))}
          </ul>
          <label className="agent-field wide">
            <span>用户消息</span>
            <textarea
              className="agent-chat-input"
              rows={3}
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              placeholder="输入后发送；多轮会带上以上 transcript（最多 48 条消息由服务端约束）"
              disabled={busy}
            />
          </label>
          <div className="agent-form">
            <button
              type="button"
              className="btn"
              disabled={busy || !chatInput.trim()}
              onClick={() => sendChat()}
            >
              {busy ? "请求中…" : "发送（chat）"}
            </button>
          </div>
        </div>
      ) : (
      <div className="agent-form">
        <label className="agent-field">
          <span>工具</span>
          <select
            value={tool}
            onChange={(e) => setTool(e.target.value as AgentToolName)}
          >
            <option value="search_signals">search_signals</option>
            <option value="list_feature_definitions">
              list_feature_definitions
            </option>
            <option value="submit_backtest">submit_backtest</option>
          </select>
        </label>

        {tool === "search_signals" && (
          <>
            <label className="agent-field">
              <span>limit</span>
              <input
                type="text"
                inputMode="numeric"
                value={lim}
                onChange={(e) => setLim(e.target.value)}
              />
            </label>
            <label className="agent-field">
              <span>feed</span>
              <select
                value={feed}
                onChange={(e) =>
                  setFeed(e.target.value as "all" | "chain" | "exchange")
                }
              >
                <option value="all">all</option>
                <option value="chain">chain</option>
                <option value="exchange">exchange</option>
              </select>
            </label>
            <label className="agent-field">
              <span>chain（可选）</span>
              <input
                type="text"
                value={chain}
                onChange={(e) => setChain(e.target.value)}
                placeholder="如 ETH"
              />
            </label>
          </>
        )}

        {tool === "submit_backtest" && (
          <>
            <label className="agent-field">
              <span>strategy_id</span>
              <input
                type="text"
                value={strategyId}
                onChange={(e) => setStrategyId(e.target.value)}
                placeholder="须已存在于库"
              />
            </label>
            <label className="agent-field">
              <span>strategy_version</span>
              <input
                type="text"
                inputMode="numeric"
                value={strategyVer}
                onChange={(e) => setStrategyVer(e.target.value)}
              />
            </label>
            <label className="agent-field wide">
              <span>feature_manifest_hash</span>
              <input
                type="text"
                value={manifestHash}
                onChange={(e) => setManifestHash(e.target.value)}
              />
            </label>
          </>
        )}

        <button
          type="button"
          className="btn"
          disabled={busy}
          onClick={() => sendStub()}
        >
          {busy ? "请求中…" : "发送"}
        </button>
      </div>
      )}

      {err !== null && <div className="banner err">Agent：{err}</div>}
      {out !== null && (
        <div className="detail-panel">
          <p className="meta">
            <strong>响应 JSON</strong>
          </p>
          <pre className="detail-pre agent-pre">{out}</pre>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [activeTab, setActiveTab] = useState<
    "feed" | "agent" | "intents" | "workbench"
  >("feed");
  const [health, setHealth] = useState<HealthTs | null>(null);
  const [hErr, setHErr] = useState<string | null>(null);
  const [items, setItems] = useState<UnifiedItem[] | null>(null);
  const [schemaVersion, setSchemaVersion] = useState<number | null>(null);
  const [listErr, setListErr] = useState<string | null>(null);
  const [intentItems, setIntentItems] = useState<ExecutionIntentItem[] | null>(null);
  const [intentErr, setIntentErr] = useState<string | null>(null);
  const [intentUserQ, setIntentUserQ] = useState("");
  const [strategyRows, setStrategyRows] = useState<StrategyApiRow[] | null>(
    null,
  );
  const [backtestRows, setBacktestRows] = useState<BacktestApiRow[] | null>(
    null,
  );
  const [workbenchErr, setWorkbenchErr] = useState<string | null>(null);
  const [feed, setFeed] = useState<"all" | "chain" | "exchange">("all");
  const [chainFilter, setChainFilter] = useState("");
  const [detailText, setDetailText] = useState<string | null>(null);
  const [detailErr, setDetailErr] = useState<string | null>(null);
  const [bffSessionOk, setBffSessionOk] = useState(false);
  const [bffGatePw, setBffGatePw] = useState("");
  const [bffLoginErr, setBffLoginErr] = useState<string | null>(null);

  const hasKey = useMemo(
    () => API_KEY.length > 0 || (USE_BFF_SESSION && bffSessionOk),
    [bffSessionOk],
  );

  const executionPathBanner = useMemo(() => {
    const ph = health?.python_health;
    if (ph == null || typeof ph !== "object" || Array.isArray(ph)) {
      return null;
    }
    const ep = pickExecutionPath(ph as Record<string, unknown>);
    return ep ? formatExecutionPathBanner(ep) : null;
  }, [health]);

  const loadSignals = useCallback(async () => {
    const q = new URLSearchParams();
    q.set("limit", "30");
    q.set("feed", feed);
    const c = chainFilter.trim();
    if (c && (feed === "all" || feed === "chain")) {
      q.set("chain", c);
    }
    const r = await fetch(`${API_BASE}/v1/signals?${q}`, {
      ...apiAuthFetchInit(),
      headers: apiKeyHeaders(),
    });
    const j = (await r.json()) as V1Signals;
    if (!r.ok) {
      throw new Error(`HTTP ${r.status} ${JSON.stringify(j).slice(0, 240)}`);
    }
    setItems(Array.isArray(j.items) ? j.items : []);
    setSchemaVersion(typeof j.schema_version === "number" ? j.schema_version : null);
  }, [feed, chainFilter]);

  const loadIntents = useCallback(async () => {
    const q = new URLSearchParams();
    q.set("limit", "50");
    const u = intentUserQ.trim();
    if (u.length > 0) {
      q.set("user_id", u);
    }
    const r = await fetch(`${API_BASE}/v1/execution/intents?${q}`, {
      ...apiAuthFetchInit(),
      headers: apiKeyHeaders(),
    });
    const j = (await r.json()) as V1IntentList;
    if (!r.ok) {
      throw new Error(`HTTP ${r.status} ${JSON.stringify(j).slice(0, 240)}`);
    }
    setIntentItems(Array.isArray(j.items) ? j.items : []);
  }, [API_BASE, intentUserQ]);

  const loadWorkbench = useCallback(async () => {
    const hs = { ...apiKeyHeaders() };
    const [rs, rb] = await Promise.all([
      fetch(`${API_BASE}/v1/strategies?limit=50`, {
        ...apiAuthFetchInit(),
        headers: hs,
      }),
      fetch(`${API_BASE}/v1/backtests?limit=50`, {
        ...apiAuthFetchInit(),
        headers: hs,
      }),
    ]);
    const js = (await rs.json()) as V1StrategyList;
    const jb = (await rb.json()) as V1BacktestList;
    if (!rs.ok) {
      throw new Error(`strategies HTTP ${rs.status} ${JSON.stringify(js).slice(0, 200)}`);
    }
    if (!rb.ok) {
      throw new Error(`backtests HTTP ${rb.status} ${JSON.stringify(jb).slice(0, 200)}`);
    }
    setStrategyRows(Array.isArray(js.items) ? js.items : []);
    setBacktestRows(Array.isArray(jb.items) ? jb.items : []);
  }, [API_BASE]);

  const loadSignalDetail = useCallback(
    async (row: UnifiedItem) => {
      const src = detailSourceFromRow(row);
      const rid = row.row_id;
      if (src == null) {
        setDetailErr(`未知 source_table：${row.source_table ?? "—"}`);
        setDetailText(null);
        return;
      }
      if (rid == null || rid < 1) {
        setDetailErr("缺少有效 row_id");
        setDetailText(null);
        return;
      }
      setDetailErr(null);
      try {
        const r = await fetch(`${API_BASE}/v1/signals/${src}/${rid}`, {
          ...apiAuthFetchInit(),
          headers: apiKeyHeaders(),
        });
        const j = (await r.json()) as { item?: UnifiedItem };
        if (!r.ok) {
          throw new Error(`HTTP ${r.status} ${JSON.stringify(j).slice(0, 280)}`);
        }
        setDetailText(JSON.stringify(j.item ?? j, null, 2));
      } catch (e) {
        setDetailText(null);
        setDetailErr(e instanceof Error ? e.message : String(e));
      }
    },
    [API_BASE],
  );

  useEffect(() => {
    if (!USE_BFF_SESSION || API_KEY.length > 0) return;
    let cancelled = false;
    (async () => {
      try {
        const r = await fetch(`${API_BASE}/v1/announcements?limit=1`, {
          credentials: "include",
        });
        if (!cancelled && r.ok) setBffSessionOk(true);
      } catch {
        /* 忽略：可能尚未登录 */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [API_BASE]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const r = await fetch(`${API_BASE}/health`);
        const j = (await r.json()) as HealthTs;
        if (!cancelled) {
          setHealth(j);
          setHErr(r.ok ? null : `HTTP ${r.status}`);
        }
      } catch (e) {
        if (!cancelled) {
          setHErr(e instanceof Error ? e.message : String(e));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [API_BASE]);

  useEffect(() => {
    if (!hasKey || activeTab !== "feed") return;
    let cancelled = false;
    (async () => {
      try {
        await loadSignals();
        if (!cancelled) {
          setListErr(null);
        }
      } catch (e) {
        if (!cancelled) {
          setListErr(e instanceof Error ? e.message : String(e));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [hasKey, loadSignals, activeTab]);

  useEffect(() => {
    if (!hasKey || activeTab !== "intents") return;
    let cancelled = false;
    (async () => {
      try {
        await loadIntents();
        if (!cancelled) setIntentErr(null);
      } catch (e) {
        if (!cancelled) {
          setIntentErr(e instanceof Error ? e.message : String(e));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [hasKey, loadIntents, activeTab]);

  useEffect(() => {
    if (!hasKey || activeTab !== "workbench") return;
    let cancelled = false;
    (async () => {
      try {
        await loadWorkbench();
        if (!cancelled) setWorkbenchErr(null);
      } catch (e) {
        if (!cancelled) {
          setWorkbenchErr(e instanceof Error ? e.message : String(e));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [hasKey, loadWorkbench, activeTab]);

  const submitBffLogin = useCallback(async () => {
    setBffLoginErr(null);
    try {
      const r = await fetch(`${API_BASE}/auth/session`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: bffGatePw }),
      });
      const j = (await r.json()) as { detail?: string; error?: string };
      if (!r.ok) {
        setBffLoginErr(
          typeof j.detail === "string"
            ? j.detail
            : typeof j.error === "string"
              ? j.error
              : `HTTP ${r.status}`,
        );
        return;
      }
      setBffSessionOk(true);
      setBffGatePw("");
    } catch (e) {
      setBffLoginErr(e instanceof Error ? e.message : String(e));
    }
  }, [API_BASE, bffGatePw]);

  const bffLogout = useCallback(async () => {
    try {
      await fetch(`${API_BASE}/auth/session/logout`, {
        method: "POST",
        credentials: "include",
      });
    } catch {
      /* ignore */
    }
    setBffSessionOk(false);
  }, [API_BASE]);

  return (
    <>
      <h1>AlphaEngine · 机会流（只读）</h1>
      <nav className="tabs" aria-label="主导航">
        <button
          type="button"
          className={activeTab === "feed" ? "tab tab-active" : "tab"}
          onClick={() => setActiveTab("feed")}
        >
          机会流
        </button>
        <button
          type="button"
          className={activeTab === "agent" ? "tab tab-active" : "tab"}
          onClick={() => setActiveTab("agent")}
        >
          Agent 工具
        </button>
        <button
          type="button"
          className={activeTab === "intents" ? "tab tab-active" : "tab"}
          onClick={() => setActiveTab("intents")}
        >
          执行 INTENT
        </button>
        <button
          type="button"
          className={activeTab === "workbench" ? "tab tab-active" : "tab"}
          onClick={() => setActiveTab("workbench")}
        >
          策略 / 回测
        </button>
      </nav>

      <p className="meta">
        API（TS）：<code>{API_BASE}</code> — 不直连 Python <code>8787</code>。
      </p>

      {hErr !== null && (
        <div className="banner err">
          <strong>/health</strong> 失败：{hErr}（请先启动{" "}
          <code>services/api-ts</code>）
        </div>
      )}
      {health && (
        <div className={health.ok ? "banner ok" : "banner err"}>
          <div>
            TS <strong>/health</strong>：stack ok={String(health.ok)} ·{" "}
            <code>gateway_ok</code>={String(health.gateway_ok ?? false)} · gateway{" "}
            <code>{health.service ?? "—"}</code> · Python{" "}
            <code>{health.python_api_base ?? "—"}</code>
            {health.python_reachable === false && health.python_health_error ? (
              <>
                {" "}
                · <span className="meta">unreachable: {health.python_health_error}</span>
              </>
            ) : null}
          </div>
          {health.python_health ? (
            <p className="meta" style={{ margin: "0.35rem 0 0 0" }}>
              上游 <code>/health</code>
              {health.python_health.db_ok !== undefined
                ? `: db_ok=${String(health.python_health.db_ok)}`
                : ""}{" "}
              · 管道轮次 exch=
              {pipelineRoundOneLine(health.python_health.pipeline_exchange_round)}{" "}
              · chain=
              {pipelineRoundOneLine(health.python_health.pipeline_chain_round)}
            </p>
          ) : null}
          {executionPathBanner !== null ? (
            <p className="meta" style={{ margin: "0.3rem 0 0 0" }}>
              {executionPathBanner}
            </p>
          ) : null}
          {health.python_health ? (
            <SourceHealthInlineTable raw={health.python_health.source_health} />
          ) : null}
          {health.python_health ? (
            <details
              className="health-raw"
              style={{ marginTop: "0.45rem" }}
            >
              <summary className="meta">
                上游 <code>python_health</code> 完整 JSON（展开排障）
              </summary>
              <pre
                className="detail-pre"
                style={{
                  marginTop: "0.35rem",
                  maxHeight: "22rem",
                  overflow: "auto",
                }}
              >
                {JSON.stringify(health.python_health, null, 2)}
              </pre>
            </details>
          ) : null}
        </div>
      )}

      {USE_BFF_SESSION && API_KEY.length === 0 && !bffSessionOk && (
        <div className="banner warn">
          <p className="meta" style={{ marginTop: 0 }}>
            <strong>BFF 会话</strong>：输入网关侧浏览器口令（≠ Python <code>SIGNALX_API_KEY</code>）。TS
            须配置 <code>SIGNALX_TS_BROWSER_GATE_PASSWORD</code> 与同源或{" "}
            <code>SIGNALX_TS_CORS_ORIGIN</code>。
          </p>
          {bffLoginErr !== null && (
            <div className="banner err" style={{ marginBottom: "0.5rem" }}>
              {bffLoginErr}
            </div>
          )}
          <div className="agent-form" style={{ alignItems: "flex-end" }}>
            <label className="agent-field wide">
              <span>浏览器口令</span>
              <input
                type="password"
                autoComplete="current-password"
                value={bffGatePw}
                onChange={(e) => setBffGatePw(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") void submitBffLogin();
                }}
              />
            </label>
            <button
              type="button"
              className="btn"
              onClick={() => void submitBffLogin()}
            >
              登录
            </button>
          </div>
        </div>
      )}

      {!USE_BFF_SESSION && !hasKey && (
        <div className="banner warn">
          未设置 <code>VITE_ALPHAENGINE_API_KEY</code>（或兼容{" "}
          <code>VITE_SIGNALX_API_KEY</code>
          ）：仅校验网关。可将 <code>VITE_USE_BFF_SESSION=1</code> 改用 Cookie；否则在{" "}
          <code>apps/web/.env.local</code> 配置 Key（勿提交）。
        </div>
      )}

      {USE_BFF_SESSION && API_KEY.length === 0 && bffSessionOk && (
        <div className="banner ok">
          已通过 <strong>BFF</strong> 会话鉴权（API Key 仅在网关）。{" "}
          <button
            type="button"
            className="btn btn-ghost btn-small"
            onClick={() => void bffLogout()}
          >
            退出
          </button>
        </div>
      )}

      {activeTab === "feed" && (
        <>
          {hasKey && (
            <div className="toolbar">
              <label>
                类型{" "}
                <select
                  value={feed}
                  onChange={(e) =>
                    setFeed(e.target.value as "all" | "chain" | "exchange")
                  }
                >
                  <option value="all">全部（链上 flow + 交易所 event）</option>
                  <option value="chain">链上（scored · surface_type=flow）</option>
                  <option value="exchange">引擎/交易所（surface_type=event）</option>
                </select>
              </label>
              <label>
                链筛选{" "}
                <input
                  type="text"
                  placeholder="如 ETH（可选，精确匹配）"
                  value={chainFilter}
                  onChange={(e) => setChainFilter(e.target.value)}
                  disabled={feed === "exchange"}
                />
              </label>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setListErr(null);
                  loadSignals().catch((e) =>
                    setListErr(e instanceof Error ? e.message : String(e)),
                  );
                }}
              >
                刷新
              </button>
            </div>
          )}

          {listErr !== null && (
            <div className="banner err">列表：{listErr}</div>
          )}

          {hasKey && items !== null && (
            <>
              <p className="meta">
                <code>GET /v1/signals</code> ·{" "}
                <code>schema_version</code>={schemaVersion ?? "—"} · 条数{" "}
                {items.length}
              </p>
              <p className="meta legend">
                <strong>类型标签</strong>：
                <span className="legend-flow">Flow</span> = 链上态势；{" "}
                <span className="legend-event">Event</span> = 交易所离散事件。
              </p>
              <ul className="feed">
                {items.length === 0 ? (
                  <li>（无数据 — 换筛选条件或等待管道入库）</li>
                ) : (
                  items.map((row) => {
                    const surf = surfaceTypePresentation(row.surface_type);
                    const surfKey = (row.surface_type ?? "x").toLowerCase();
                    const surfClass =
                      surfKey === "flow" || surfKey === "event"
                        ? `surf-${surfKey}`
                        : "surf-unknown";
                    return (
                    <li key={row.signal_ref ?? String(row.row_id)}>
                      <div className="row-head">
                        <span
                          className={`pill ${surfClass}`}
                          title={surf.hint}
                        >
                          {surf.label}
                        </span>
                        <span className="pill feed-tag" title="数据源">
                          {row.feed ?? "?"}
                        </span>
                        <strong>{row.title}</strong>
                      </div>
                      <div className="row-meta">
                        <code>{row.signal_ref}</code> · {row.source_table} #
                        {row.row_id}
                        {row.signal_id ? (
                          <>
                            {" "}
                            · ULID <code>{row.signal_id}</code>
                          </>
                        ) : null}
                      </div>
                      {row.intelligence_summary &&
                      (row.intelligence_summary.source_agreement != null ||
                        row.intelligence_summary.confidence != null) ? (
                        <div className="row-meta">
                          情报：{row.intelligence_summary.source_agreement ?? "—"} ·
                          conf{" "}
                          {typeof row.intelligence_summary.confidence === "number"
                            ? row.intelligence_summary.confidence.toFixed(2)
                            : "—"}
                        </div>
                      ) : null}
                      {(row.valid_from || row.valid_to) && (
                        <div className="row-meta">
                          有效窗口：{row.valid_from ?? "—"} →{" "}
                          {row.valid_to ?? "—"}
                        </div>
                      )}
                      {row.evidence && row.evidence.length > 0 && (
                        <div className="evidence">
                          证据：
                          {row.evidence.map((ev, i) =>
                            ev.url ? (
                              <a
                                key={i}
                                href={ev.url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                {ev.kind ?? "link"}
                              </a>
                            ) : null,
                          )}
                        </div>
                      )}
                      <div className="row-actions">
                        <button
                          type="button"
                          className="btn btn-small"
                          onClick={() => loadSignalDetail(row)}
                        >
                          详情（单条 API）
                        </button>
                      </div>
                    </li>
                    );
                  })
                )}
              </ul>
              {detailErr !== null && (
                <div className="banner err">详情：{detailErr}</div>
              )}
              {detailText !== null && (
                <div className="detail-panel">
                  <SignalDetailContractExtras detailText={detailText} />
                  <p className="meta">
                    <strong>单条 JSON</strong>（<code>UnifiedSignalItem</code>）
                  </p>
                  <pre className="detail-pre">{detailText}</pre>
                </div>
              )}
            </>
          )}
        </>
      )}

      {activeTab === "agent" && (
        <>
          {!hasKey ? (
            <div className="banner warn">
              配置 API Key 后可调用 <code>/agent/invoke</code>。
            </div>
          ) : (
            <AgentPanel
              apiBase={API_BASE}
              apiKey={API_KEY}
              withCredentials={USE_BFF_SESSION}
            />
          )}
        </>
      )}

      {activeTab === "workbench" && (
        <>
          <p className="meta">
            F-04 只读：<code>GET /v1/strategies</code> ·{" "}
            <code>GET /v1/backtests</code>（提交仍用 Agent 或 API POST）。
          </p>
          {!hasKey ? (
            <div className="banner warn">
              配置 API Key 或 BFF 登录后可查看策略与回测运行。
            </div>
          ) : (
            <>
              <button
                type="button"
                className="btn"
                style={{ marginBottom: "0.75rem" }}
                onClick={() => {
                  setWorkbenchErr(null);
                  loadWorkbench().catch((e) =>
                    setWorkbenchErr(
                      e instanceof Error ? e.message : String(e),
                    ),
                  );
                }}
              >
                刷新列表
              </button>
              {workbenchErr !== null && (
                <div className="banner err">Workbench：{workbenchErr}</div>
              )}
              {strategyRows !== null && (
                <>
                  <h2 className="meta" style={{ fontSize: "1rem" }}>
                    策略草稿
                  </h2>
                  {strategyRows.length === 0 ? (
                    <p className="meta">（无策略 — 可由存储/测试先行写入）</p>
                  ) : (
                    <div style={{ overflowX: "auto", marginBottom: "1rem" }}>
                      <table className="health-sources-table">
                        <thead>
                          <tr>
                            <th scope="col">strategy_id</th>
                            <th scope="col">ver</th>
                            <th scope="col">status</th>
                            <th scope="col">position</th>
                            <th scope="col">created</th>
                          </tr>
                        </thead>
                        <tbody>
                          {strategyRows.map((s) => (
                            <tr
                              key={`${s.strategy_id ?? ""}-${String(s.version ?? "")}`}
                            >
                              <td>
                                <code>{s.strategy_id ?? "—"}</code>
                              </td>
                              <td>{s.version ?? "—"}</td>
                              <td>{s.status ?? "—"}</td>
                              <td>{s.position_size ?? "—"}</td>
                              <td>{s.created_at ?? "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              )}
              {backtestRows !== null && (
                <>
                  <h2 className="meta" style={{ fontSize: "1rem" }}>
                    回测运行
                  </h2>
                  {backtestRows.length === 0 ? (
                    <p className="meta">（无回测记录）</p>
                  ) : (
                    <div style={{ overflowX: "auto" }}>
                      <table className="health-sources-table">
                        <thead>
                          <tr>
                            <th scope="col">id</th>
                            <th scope="col">strategy</th>
                            <th scope="col">ver</th>
                            <th scope="col">status</th>
                            <th scope="col">manifest</th>
                            <th scope="col">finished</th>
                          </tr>
                        </thead>
                        <tbody>
                          {backtestRows.map((b) => (
                            <tr key={String(b.id ?? "?")}>
                              <td>{b.id ?? "—"}</td>
                              <td>
                                <code>{b.strategy_id ?? "—"}</code>
                              </td>
                              <td>{b.strategy_version ?? "—"}</td>
                              <td>{b.status ?? "—"}</td>
                              <td>
                                <code>
                                  {(b.feature_manifest_hash ?? "—").slice(0, 12)}
                                  …
                                </code>
                              </td>
                              <td>{b.finished_at ?? b.created_at ?? "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </>
              )}
            </>
          )}
        </>
      )}

      {activeTab === "intents" && (
        <>
          <p className="meta">
            只读列表：<code>GET /v1/execution/intents</code>
            （F-05；半自动状态机，默认不接实盘）。
          </p>
          {executionPathBanner !== null ? (
            <div
              className="banner ok"
              style={{ marginBottom: "0.65rem", padding: "0.5rem 0.65rem" }}
            >
              <p className="meta" style={{ margin: 0 }}>
                {executionPathBanner}
              </p>
            </div>
          ) : null}
          {!hasKey ? (
            <div className="banner warn">
              配置 API Key 或 BFF 登录后可拉取 INTENT。
            </div>
          ) : (
            <>
              <div
                className="detail-panel"
                style={{ marginBottom: "0.75rem" }}
              >
                <label className="meta" style={{ display: "block", marginBottom: "0.35rem" }}>
                  按 <code>user_id</code> 过滤（可空 = 最近全局）
                </label>
                <input
                  type="text"
                  value={intentUserQ}
                  onChange={(e) => setIntentUserQ(e.target.value)}
                  placeholder="例如 u1"
                  style={{ width: "100%", maxWidth: "20rem" }}
                />
                <button
                  type="button"
                  className="tab"
                  style={{ marginLeft: "0.5rem", marginTop: "0.35rem" }}
                  onClick={() => void loadIntents()}
                >
                  刷新
                </button>
              </div>
              {intentErr !== null && (
                <div className="banner err">INTENT：{intentErr}</div>
              )}
              {intentItems !== null && intentItems.length === 0 && (
                <p className="meta">暂无 INTENT（或过滤无结果）。</p>
              )}
              {intentItems !== null && intentItems.length > 0 && (
                <div style={{ overflowX: "auto" }}>
                  <table className="health-sources-table">
                    <thead>
                      <tr>
                        <th scope="col">id</th>
                        <th scope="col">user</th>
                        <th scope="col">exch</th>
                        <th scope="col">symbol</th>
                        <th scope="col">side</th>
                        <th scope="col">qty</th>
                        <th scope="col">state</th>
                        <th scope="col">dry_run</th>
                      </tr>
                    </thead>
                    <tbody>
                      {intentItems.map((row) => (
                        <tr key={String(row.intent_id ?? "?")}>
                          <td>{row.intent_id ?? "—"}</td>
                          <td>{row.user_id ?? "—"}</td>
                          <td>{row.exchange ?? "—"}</td>
                          <td>{row.symbol ?? "—"}</td>
                          <td>{row.side ?? "—"}</td>
                          <td>{row.quantity ?? "—"}</td>
                          <td>{row.state ?? "—"}</td>
                          <td>
                            {row.dry_run_submit &&
                            typeof row.dry_run_submit.order_id === "string"
                              ? String(row.dry_run_submit.order_id).slice(0, 24)
                              : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </>
      )}

      <footer className="disclosure" role="note">
        本应用仅展示可溯源情报与工具调试，不构成投资建议。过往表现或任何指标均不代表未来收益；回测与执行能力（若启用）须结合披露与自担风险（DYOR）。参见 PRD §9.3。
      </footer>
    </>
  );
}
