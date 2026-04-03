"""管道轮次快照在 PostgreSQL 上的 round-trip。

**DSN 优先级**（择一即可跑通本文件）：

1. **ALPHAENGINE_TEST_DATABASE_URL**：推荐专用测库。
2. **DATABASE_URL**：仅当 **`ALPHAENGINE_PG_TESTS_USE_DATABASE_URL=1`** 时参与（与 Bot/API 共用同一库时请确认可写、且 fixture 会短暂改写 `bot_metadata` 两条 pipeline 键后恢复）。

未匹配到 DSN 时 **skip**（默认 CI 不受影响）。

**本机 Postgres**（与 CI 同凭证）：`infra/postgres/docker-compose.yml` + `infra/postgres/README.md`。
"""
from __future__ import annotations

import os

import pytest

from core.intelligence.storage import Storage
from tests.pg_integration_schema import ensure_integration_schema

pytestmark = pytest.mark.postgres


def _truthy_env(key: str) -> bool:
    v = (os.environ.get(key) or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def _postgres_test_dsn() -> str:
    explicit = (os.environ.get("ALPHAENGINE_TEST_DATABASE_URL") or "").strip()
    if explicit:
        return explicit
    if _truthy_env("ALPHAENGINE_PG_TESTS_USE_DATABASE_URL"):
        return (os.environ.get("DATABASE_URL") or "").strip()
    return ""


@pytest.fixture
def pg_storage():
    dsn = _postgres_test_dsn()
    if not dsn:
        pytest.skip(
            "无 PG DSN：设置 ALPHAENGINE_TEST_DATABASE_URL，或对真实库开启 "
            "ALPHAENGINE_PG_TESTS_USE_DATABASE_URL=1 且配置 DATABASE_URL"
        )
    low = dsn.lower()
    if not (low.startswith("postgresql://") or low.startswith("postgres://")):
        pytest.skip("DSN 须为 postgresql:// 或 postgres://")

    st = Storage(dsn)
    ensure_integration_schema(st)
    ex_k = "pipeline_exchange_round_v1"
    ch_k = "pipeline_chain_round_v1"
    prev_ex = st.get_bot_meta(ex_k)
    prev_ch = st.get_bot_meta(ch_k)
    try:
        yield st
    finally:
        _restore_bot_meta(st, ex_k, prev_ex)
        _restore_bot_meta(st, ch_k, prev_ch)


def _restore_bot_meta(st: Storage, key: str, prev: str | None) -> None:
    if prev is not None:
        st.set_bot_meta(key, prev)
        return
    with st._connect() as conn:
        st._ex(conn, "DELETE FROM bot_metadata WHERE key = ?", (key,))


def test_pipeline_exchange_round_snapshot_postgres_roundtrip(pg_storage: Storage):
    st = pg_storage
    st.set_pipeline_exchange_round_snapshot(
        sources={"OKX": {"ok": True, "items_fetched": 5}}
    )
    snap = st.get_pipeline_exchange_round_snapshot()
    assert snap is not None
    assert snap.get("schema_version") == 1
    assert snap.get("kind") == "exchange"
    assert snap.get("finished_at")
    src = snap.get("sources") or {}
    assert src["OKX"]["ok"] is True
    assert src["OKX"]["items_fetched"] == 5
    ep = snap.get("execution_path") or {}
    assert ep.get("auto_submit_from_pipeline") is False


def test_pipeline_chain_round_snapshot_postgres_roundtrip(pg_storage: Storage):
    st = pg_storage
    st.set_pipeline_chain_round_snapshot(
        sources={
            "GeckoTerminal": {"ok": True, "pools_fetched": 2},
            "summary": {"pools_in_run": 2},
        }
    )
    snap = st.get_pipeline_chain_round_snapshot()
    assert snap is not None and snap.get("kind") == "chain"
    assert (snap.get("sources") or {}).get("GeckoTerminal", {}).get("pools_fetched") == 2
    assert (snap.get("execution_path") or {}).get("intent_api_path") == "/v1/execution/intents"
