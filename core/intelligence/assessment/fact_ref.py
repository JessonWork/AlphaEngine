"""Stable ``fact_ref`` strings for 信息层 → 情报层追溯（002）。"""
from __future__ import annotations

import hashlib
from collections.abc import Sequence

_MAX_LEN = 512


def validate_fact_ref(ref: str) -> str:
    """
    规范化并校验 ``fact_ref``（如 ``announcement:42``、``exchange_announcement:announcement:42``）。
    抛出 ``ValueError`` 若非法。
    """
    r = (ref or "").strip()
    if not r or len(r) > _MAX_LEN:
        raise ValueError("fact_ref must be non-empty and <= 512 chars")
    if ":" not in r:
        raise ValueError("fact_ref must contain ':' (prefix:rest)")
    prefix, _, rest = r.partition(":")
    if not prefix.strip() or not rest.strip():
        raise ValueError("fact_ref prefix and body required")
    return r


def fact_fingerprint(fact_refs: Sequence[str]) -> str:
    """对事实引用集合做排序去重后 SHA256，供 assessment 幂等 upsert。"""
    norm = sorted({validate_fact_ref(r) for r in fact_refs})
    raw = "\n".join(norm).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def announcement_fact_ref(announcement_id: int) -> str:
    """与 ``FactEnvelope`` storage_fact_key ``announcement:<id>`` 对齐。"""
    return f"announcement:{int(announcement_id)}"


def scored_signal_fact_ref(scored_signal_id: int) -> str:
    """链上 scored_snapshots 主键引用（002）。"""
    return f"scored_signal:{int(scored_signal_id)}"
