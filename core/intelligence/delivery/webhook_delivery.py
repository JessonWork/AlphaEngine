"""Optional outbound JSON webhooks (exchange + chain events).

002：``exchange_announcement`` / ``chain_signal`` / ``engine_fusion`` 根级均可选 ``intelligence_summary``
（与 ``intelligence_summary_dict_from_assessment_row`` / ``GET /v1/signals`` 子集同形）；无投资建议表述。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from ..normalization.models import ExchangeAnnouncement
    from ...analysis.signals import ScoredSignal

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1


def exchange_announcement_payload(
    ann: "ExchangeAnnouncement",
    *,
    priority_tier: str | None = None,
    signal_id: int | None = None,
    engine_signal: dict[str, Any] | None = None,
    intelligence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": "exchange_announcement",
        "exchange": ann.exchange,
        "event_type": ann.event_type.value,
        "url": ann.url,
        "published_at": ann.published_at,
        "raw_title": ann.raw_title,
        "token": ann.token,
        "symbol": ann.symbol,
        "contract_type": ann.contract_type,
        "effective_at": ann.effective_at,
        "emitted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if priority_tier:
        pt = str(priority_tier).strip().upper()
        if pt in ("S", "A", "B", "C"):
            payload["priority_tier"] = pt
    if signal_id is not None:
        try:
            payload["signal_id"] = int(signal_id)
        except (TypeError, ValueError):
            pass
    if engine_signal:
        payload["engine_signal"] = engine_signal
    _ps: str | None = None
    if isinstance(engine_signal, dict):
        _r = engine_signal.get("public_signal_id")
        if _r is not None and str(_r).strip():
            _ps = str(_r).strip()
    if _ps:
        payload["public_signal_id"] = _ps
    if isinstance(intelligence_summary, dict) and intelligence_summary:
        payload["intelligence_summary"] = intelligence_summary
    return payload


def scored_signal_payload(
    signal: "ScoredSignal",
    *,
    signal_id: int | None = None,
    scored_signal_id: int | None = None,
    public_signal_id: str | None = None,
    chain_public_signal_id: str | None = None,
    intelligence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cs = signal.chain_signal
    chain_block = None
    if cs:
        chain_block = {
            "symbol": cs.symbol,
            "initial_liquidity_usd": cs.initial_liquidity_usd,
            "volume_24h_usd": cs.volume_24h_usd,
            "dex": cs.dex,
        }
    xs = signal.x_signal
    x_block = None
    if xs:
        x_block = {
            "token_symbol": xs.token_symbol,
            "kol_mention_count": xs.kol_mention_count,
        }
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": "chain_signal",
        "token_address": signal.token_address,
        "chain": signal.chain,
        "symbol": signal.symbol,
        "tier": signal.tier.value,
        "total_score": signal.total_score,
        "chain_score": signal.chain_score,
        "x_score": signal.x_score,
        "exchange_score": signal.exchange_score,
        "on_main_exchanges": signal.on_main_exchanges,
        "on_secondary_exchanges": signal.on_secondary_exchanges,
        "dex_url": signal.dex_url,
        "scored_at": signal.scored_at,
        "chain_signal": chain_block,
        "x_signal": x_block,
        "emitted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if signal_id is not None:
        try:
            payload["signal_id"] = int(signal_id)
        except (TypeError, ValueError):
            pass
    if scored_signal_id is not None:
        try:
            payload["scored_signal_id"] = int(scored_signal_id)
        except (TypeError, ValueError):
            pass
    if public_signal_id is not None and str(public_signal_id).strip():
        payload["public_signal_id"] = str(public_signal_id).strip()
    if chain_public_signal_id is not None and str(chain_public_signal_id).strip():
        payload["chain_public_signal_id"] = str(chain_public_signal_id).strip()
    if isinstance(intelligence_summary, dict) and intelligence_summary:
        payload["intelligence_summary"] = intelligence_summary
    return payload


def engine_fusion_payload(
    fusion: dict[str, Any],
    *,
    intelligence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Listing + chain fusion row persisted to engine_signals (`FUSED_LISTING_ONCHAIN`)."""
    out: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": "engine_fusion",
        "engine_signal_id": fusion.get("engine_signal_id"),
        "signal_key": fusion.get("signal_key"),
        "fusion_kind": fusion.get("kind"),
        "score": fusion.get("score"),
        "severity_tier": fusion.get("severity_tier"),
        "symbol": fusion.get("symbol"),
        "exchange_listing_engine_id": fusion.get("exchange_listing_engine_id"),
        "scored_signal_id": fusion.get("scored_signal_id"),
        "emitted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    fp = fusion.get("public_signal_id")
    if fp is not None and str(fp).strip():
        out["public_signal_id"] = str(fp).strip()
    if isinstance(intelligence_summary, dict) and intelligence_summary:
        out["intelligence_summary"] = intelligence_summary
    return out


async def deliver_webhook(
    url: str,
    payload: dict[str, Any],
    *,
    secret: str = "",
    timeout: float = 10.0,
) -> None:
    body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    headers = {"Content-Type": "application/json; charset=utf-8"}
    sec = (secret or "").strip()
    if sec:
        digest = hmac.new(sec.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-AlphaEngine-Signature"] = f"sha256={digest}"
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, content=body, headers=headers)
        resp.raise_for_status()


async def deliver_webhook_from_config(cfg: dict, payload: dict[str, Any]) -> None:
    """No-op if WEBHOOK_URL unset; logs warning on failure, does not raise."""
    url = (cfg.get("webhook_url") or "").strip()
    if not url:
        return
    timeout = float(cfg.get("webhook_timeout_seconds") or 10.0)
    secret = str(cfg.get("webhook_secret") or "")
    try:
        await deliver_webhook(url, payload, secret=secret, timeout=timeout)
    except Exception as e:
        logger.warning("Webhook delivery failed (%s): %s", payload.get("kind"), e)
