/**
 * 出站 Webhook 类型与 `kind` 收窄（对齐 OpenAPI `WebhookOutboundPayload`）。
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  webhookPayloadKind,
  type WebhookChainSignal,
  type WebhookEngineFusion,
  type WebhookExchangeAnnouncement,
} from "../src/webhook-outbound.js";

test("webhookPayloadKind narrows exchange_announcement", () => {
  const raw = {
    schema_version: 1,
    kind: "exchange_announcement",
    exchange: "Binance",
    event_type: "spot_listing",
    url: "https://x",
    published_at: "2026-01-01T00:00:00Z",
    raw_title: "t",
    emitted_at: "2026-01-01T00:01:00Z",
    intelligence_summary: {
      intelligence_assessment_id: 3,
      source_agreement: "single_source",
      confidence: 0.6,
    },
  } satisfies WebhookExchangeAnnouncement;
  assert.equal(webhookPayloadKind(raw), "exchange_announcement");
});

test("webhookPayloadKind narrows chain_signal", () => {
  const raw = {
    schema_version: 1,
    kind: "chain_signal",
    token_address: "0xab",
    chain: "ETH",
    symbol: "TK",
    tier: "S",
    total_score: 80,
    chain_score: 50,
    x_score: 10,
    exchange_score: 20,
    on_main_exchanges: false,
    on_secondary_exchanges: false,
    scored_at: "2026-01-01T00:00:00Z",
    emitted_at: "2026-01-01T00:01:00Z",
  } satisfies WebhookChainSignal;
  assert.equal(webhookPayloadKind(raw), "chain_signal");
});

test("webhookPayloadKind narrows engine_fusion", () => {
  const raw = {
    schema_version: 1,
    kind: "engine_fusion",
    emitted_at: "2026-01-01T00:01:00Z",
    fusion_kind: "FUSED_LISTING_ONCHAIN",
    engine_signal_id: 9,
  } satisfies WebhookEngineFusion;
  assert.equal(webhookPayloadKind(raw), "engine_fusion");
});

test("webhookPayloadKind rejects unknown", () => {
  assert.equal(webhookPayloadKind({ kind: "other" }), null);
  assert.equal(webhookPayloadKind(null), null);
});
