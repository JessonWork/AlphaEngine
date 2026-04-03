/**
 * Python 管道出站 Webhook JSON（POST `WEBHOOK_URL`）——与仓库根
 * `contracts/schemas/openapi-ts.yaml` 中 `IntelligenceSummary` / `Webhook*` 组件对齐。
 *
 * 本网关 **不** 提供接收 Webhook 的路由；此模块供 monorepo 内订阅方、CLI 或复制型项目做类型与收窄。
 */
export const WEBHOOK_SCHEMA_VERSION = 1 as const;

/** OpenAPI · `IntelligenceSummary`（与 `GET /v1/signals` 摘要子集同形）。 */
export interface IntelligenceSummary {
  intelligence_assessment_id: number;
  public_assessment_id?: string | null;
  source_agreement: string;
  confidence: number;
  subject_type?: string;
  assessment_kind?: string;
  fact_refs?: string[];
}

export interface WebhookExchangeAnnouncement {
  schema_version: typeof WEBHOOK_SCHEMA_VERSION;
  kind: "exchange_announcement";
  exchange: string;
  event_type: string;
  url: string;
  published_at: string;
  raw_title: string;
  emitted_at: string;
  token?: string | null;
  symbol?: string | null;
  contract_type?: string | null;
  effective_at?: string | null;
  priority_tier?: string | null;
  signal_id?: number | null;
  public_signal_id?: string | null;
  engine_signal?: Record<string, unknown>;
  intelligence_summary?: IntelligenceSummary | null;
}

export interface WebhookChainSignal {
  schema_version: typeof WEBHOOK_SCHEMA_VERSION;
  kind: "chain_signal";
  token_address: string;
  chain: string;
  symbol: string;
  tier: string;
  total_score: number;
  chain_score: number;
  x_score: number;
  exchange_score: number;
  on_main_exchanges: boolean;
  on_secondary_exchanges: boolean;
  scored_at: string;
  emitted_at: string;
  dex_url?: string | null;
  chain_signal?: Record<string, unknown> | null;
  x_signal?: Record<string, unknown> | null;
  signal_id?: number | null;
  scored_signal_id?: number | null;
  public_signal_id?: string | null;
  chain_public_signal_id?: string | null;
  intelligence_summary?: IntelligenceSummary | null;
}

export interface WebhookEngineFusion {
  schema_version: typeof WEBHOOK_SCHEMA_VERSION;
  kind: "engine_fusion";
  emitted_at: string;
  engine_signal_id?: number | null;
  signal_key?: string | null;
  fusion_kind?: string | null;
  score?: number | null;
  severity_tier?: string | null;
  symbol?: string | null;
  exchange_listing_engine_id?: number | null;
  scored_signal_id?: number | null;
  public_signal_id?: string | null;
  intelligence_summary?: IntelligenceSummary | null;
}

export type WebhookOutboundPayload =
  | WebhookExchangeAnnouncement
  | WebhookChainSignal
  | WebhookEngineFusion;

export type WebhookPayloadKind = WebhookOutboundPayload["kind"];

/** 收窄 `kind`，用于对接方在 `JSON.parse` 后分支。 */
export function webhookPayloadKind(body: unknown): WebhookPayloadKind | null {
  if (body === null || typeof body !== "object") return null;
  const k = (body as { kind?: unknown }).kind;
  if (
    k === "exchange_announcement" ||
    k === "chain_signal" ||
    k === "engine_fusion"
  ) {
    return k;
  }
  return null;
}
