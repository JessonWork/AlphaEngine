"""pay_wallet_bindings + crypto_payment_txs."""

from core.intelligence.storage import Storage


def test_pay_wallet_bind_and_grant(tmp_path, postgres_dsn):
    db = tmp_path / "t.db"
    s = Storage(postgres_dsn)
    s.init_db()
    s.ensure_subscribers_table()
    s.subscriber_add_if_missing(4242, default_plan="free")

    ok, reason = s.pay_wallet_set(
        4242, "0x1111111111111111111111111111111111111111"
    )
    assert ok and reason == "ok"
    assert (
        s.pay_wallet_chat_for("0x1111111111111111111111111111111111111111")
        == 4242
    )

    ok2 = s.crypto_payment_record_and_grant_pro(
        tx_hash="0x" + "ab" * 32,
        chat_id=4242,
        from_wallet="0x1111111111111111111111111111111111111111",
        to_wallet="0x2222222222222222222222222222222222222222",
        value_raw=2_000_000,
        block_number=1,
    )
    assert ok2 is True
    row = s.subscriber_get(4242)
    assert row and row["plan"] == "pro"

    ok_dup = s.crypto_payment_record_and_grant_pro(
        tx_hash="0x" + "ab" * 32,
        chat_id=4242,
        from_wallet="0x1111111111111111111111111111111111111111",
        to_wallet="0x2222222222222222222222222222222222222222",
        value_raw=2_000_000,
        block_number=1,
    )
    assert ok_dup is False


def test_pay_wallet_one_wallet_per_chat_switch(tmp_path, postgres_dsn):
    db = tmp_path / "u.db"
    s = Storage(postgres_dsn)
    s.init_db()
    s.ensure_subscribers_table()
    s.subscriber_add_if_missing(1, default_plan="free")
    assert s.pay_wallet_set(1, "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")[0]
    assert s.pay_wallet_set(1, "0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")[0]
    assert s.pay_wallet_chat_for("0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa") is None
    assert s.pay_wallet_chat_for("0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb") == 1


def test_pay_wallet_conflict_two_chats(tmp_path, postgres_dsn):
    db = tmp_path / "v.db"
    s = Storage(postgres_dsn)
    s.init_db()
    s.ensure_subscribers_table()
    s.subscriber_add_if_missing(1, default_plan="free")
    s.subscriber_add_if_missing(2, default_plan="free")
    w = "0xcccccccccccccccccccccccccccccccccccccccc"
    assert s.pay_wallet_set(1, w)[0]
    ok, reason = s.pay_wallet_set(2, w)
    assert not ok and reason == "wallet_in_use"
