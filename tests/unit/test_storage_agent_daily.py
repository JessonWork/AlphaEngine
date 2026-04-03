"""T-051：api_agent_daily 配额（SQLite）。"""
from __future__ import annotations

import pytest

from core.intelligence.storage import Storage


def test_agent_turn_unlimited_when_quota_zero(tmp_path, postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ok, n = st.agent_try_consume_turn("k", limit_per_day=0)
    assert ok is True and n == 0


def test_agent_turn_daily_cap(tmp_path, postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_signals_db()
    ok1, u1 = st.agent_try_consume_turn("secret", limit_per_day=2)
    ok2, u2 = st.agent_try_consume_turn("secret", limit_per_day=2)
    ok3, u3 = st.agent_try_consume_turn("secret", limit_per_day=2)
    assert ok1 and ok2 and u1 == 1 and u2 == 2
    assert ok3 is False and u3 == 2


def test_agent_turn_distinct_keys(tmp_path, postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_signals_db()
    assert st.agent_try_consume_turn("a", limit_per_day=1)[0] is True
    assert st.agent_try_consume_turn("b", limit_per_day=1)[0] is True


def test_agent_turn_requires_key(tmp_path, postgres_dsn):
    st = Storage(postgres_dsn)
    st.init_signals_db()
    with pytest.raises(ValueError, match="api_key"):
        st.agent_try_consume_turn("   ", limit_per_day=5)
