"""F-05：execution_intents 列表查询。"""
from __future__ import annotations

from core.intelligence.storage import Storage


def test_intent_list_order_and_filter(tmp_path, postgres_dsn):
    db = tmp_path / "il.db"
    st = Storage(postgres_dsn)
    st.init_signals_db()
    i1 = st.intent_create(
        user_id="alice",
        exchange="okx",
        symbol="BTC-USDT",
        side="buy",
        quantity="0.1",
    )
    i2 = st.intent_create(
        user_id="bob",
        exchange="okx",
        symbol="ETH-USDT",
        side="sell",
        quantity="0.2",
    )
    for rows, expect_len, first_id in (
        (st.intent_list(limit=10), 2, i2),
        (st.intent_list(user_id="alice", limit=10), 1, i1),
        (st.intent_list(user_id="bob", limit=10), 1, i2),
    ):
        assert len(rows) == expect_len
        assert int(rows[0]["id"]) == first_id
        assert rows[0]["state"] == "draft"
