"""ingest_runs（D-01 幂等表）。"""
from __future__ import annotations

import pytest

from core.intelligence.storage import Storage


def test_ingest_mark_success_and_has(tmp_path, postgres_dsn):
    db = tmp_path / "ing.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    assert not st.ingest_has_succeeded("j", "k")
    st.ingest_mark_success("j", "k")
    assert st.ingest_has_succeeded("j", "k")


def test_ingest_mark_failure_increments(tmp_path, postgres_dsn):
    db = tmp_path / "ing2.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    st.ingest_mark_failure("j", "k", "e1")
    with st._connect() as conn:
        row = st._ex(
            conn,
            "SELECT status, attempts FROM ingest_runs WHERE job_type=? AND idempotency_key=?",
            ("j", "k"),
        ).fetchone()
    assert row is not None
    assert row[0] == "failed"
    assert row[1] == 1


def test_ingest_empty_keys(tmp_path, postgres_dsn):
    db = tmp_path / "ing3.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    assert not st.ingest_has_succeeded("", "x")
    assert not st.ingest_has_succeeded("x", "")
    with pytest.raises(ValueError):
        st.ingest_mark_success("", "a")
