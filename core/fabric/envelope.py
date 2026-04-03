"""Build `FactEnvelope` from ingestion models (Fabric outputs)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from ulid import ULID

from ..domain import FactEnvelope

if TYPE_CHECKING:
    from ..intelligence.normalization.models import ExchangeAnnouncement


def _parse_event_time(published_at: str | None) -> datetime | None:
    if not published_at:
        return None
    raw = published_at.strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def fact_envelope_from_exchange_announcement(
    ann: "ExchangeAnnouncement",
    *,
    storage_fact_key: str | None = None,
) -> FactEnvelope:
    """
    将已解析的交易所公告转为统一事实包（供 Event/Fact Store 与编排层使用）。

    storage_fact_key: 可选的稳定 id（例如 ``announcement:<db_id>``），缺省则生成 ULID；
        与 ``core.intelligence.assessment.fact_ref.announcement_fact_ref`` / ``validate_fact_ref``（002）对齐。
    """
    now = datetime.now(timezone.utc)
    et = _parse_event_time(ann.published_at)
    fid = storage_fact_key or f"fact_{ULID()}"
    sym = ann.symbol or ann.token or ""
    entities: dict[str, Any] = {
        "exchange": ann.exchange,
        "symbol": sym,
        "token": ann.token,
    }
    payload: dict[str, Any] = {
        "event_type": ann.event_type.value,
        "contract_type": ann.contract_type,
        "effective_at": ann.effective_at,
        "url": ann.url,
        "raw_title": ann.raw_title,
    }
    return FactEnvelope(
        fact_id=fid,
        fact_type="exchange_announcement",
        source=f"{ann.exchange.lower()}_announcement",
        event_time=et,
        ingest_time=now,
        entities=entities,
        payload=payload,
        confidence=0.95,
        version=1,
        status="active",
    )
