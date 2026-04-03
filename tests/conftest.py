"""pytest：Storage 仅连 PostgreSQL；get_config() 需合法 DATABASE_URL（无则注入占位，不连库）。"""
from __future__ import annotations

import os

import pytest

from core.intelligence.storage import Storage

from tests.pg_integration_schema import ensure_integration_schema

# 跨进程/并行 pytest 共用同一 PostgreSQL 时，避免多个 TRUNCATE 交错拿表锁导致死锁
_TRUNCATE_ADVISORY_KEY = 902_010_045


def _postgres_dsn() -> str:
    for key in ("ALPHAENGINE_TEST_DATABASE_URL", "DATABASE_URL"):
        dsn = (os.environ.get(key) or "").strip()
        if dsn and (
            dsn.startswith("postgresql://") or dsn.startswith("postgres://")
        ):
            return dsn
    return ""


def pytest_configure(config: pytest.Config) -> None:
    dsn = _postgres_dsn()
    if dsn:
        os.environ.setdefault("DATABASE_URL", dsn)


@pytest.fixture(autouse=True)
def _ensure_database_url_for_get_config(request: pytest.FixtureRequest, monkeypatch):
    """未连真实库时让 get_config() 仍能解析（host 无效，仅建配置 dict）。"""
    if "storage" in request.fixturenames or "postgres_dsn" in request.fixturenames:
        return
    if os.environ.get("DATABASE_URL") or os.environ.get(
        "ALPHAENGINE_TEST_DATABASE_URL"
    ):
        return
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://config_only:unused@127.0.0.1:59999/pytest_get_config_only",
    )


def _truncate_public_tables(st: Storage) -> None:
    ensure_integration_schema(st)
    sql = """
    TRUNCATE TABLE
        harness_verification_traces,
        execution_order_legs,
        execution_plans,
        execution_intents,
        chain_signals,
        engine_signals,
        scored_signals,
        pushed_signals,
        intelligence_assessments,
        strategies,
        backtest_runs,
        api_agent_daily,
        os_audit_events,
        user_feedback,
        ingest_runs,
        subscriber_research_daily,
        subscriber_daily_push,
        subscribers,
        pay_wallet_bindings,
        crypto_payment_txs,
        exchange_signals,
        exchange_announcements,
        bot_metadata
    RESTART IDENTITY CASCADE
    """
    with st._connect() as conn:
        st._ex(conn, "SET lock_timeout = '60s'")
        st._ex(conn, "SELECT pg_advisory_lock(?)", (_TRUNCATE_ADVISORY_KEY,))
        try:
            st._ex(conn, sql)
        finally:
            st._ex(conn, "SELECT pg_advisory_unlock(?)", (_TRUNCATE_ADVISORY_KEY,))


@pytest.fixture(scope="session")
def postgres_dsn() -> str:
    dsn = _postgres_dsn()
    if not dsn:
        pytest.skip(
            "需要 PostgreSQL：设置 ALPHAENGINE_TEST_DATABASE_URL 或 DATABASE_URL"
        )
    try:
        import psycopg

        with psycopg.connect(dsn, connect_timeout=5):
            pass
    except Exception as e:
        pytest.skip(f"无法连接 PostgreSQL（{dsn[:32]}…）: {e}")
    return dsn


@pytest.fixture
def storage(postgres_dsn: str) -> Storage:
    """每条测试前后 TRUNCATE，保证隔离。"""
    st = Storage(postgres_dsn)
    _truncate_public_tables(st)
    yield st
    _truncate_public_tables(st)
