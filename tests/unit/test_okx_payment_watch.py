from core.payments.okx_payment_watch import (
    _chain_allowed,
    _credit_key_from_row,
    _row_from_address,
)
from core.intelligence.storage import Storage


def test_credit_key_dep_preferred():
    assert (
        _credit_key_from_row({"depId": "D1", "txId": "0xabc"})
        == "okx:dep:d1"
    )


def test_credit_key_tx_fallback():
    tx = "0x" + "ab" * 32
    assert _credit_key_from_row({"txId": tx}) == f"okx:tx:{tx}"


def test_row_from_address():
    assert (
        _row_from_address({"from": "0xdAC17F958D2ee523a2206206994597C13D831ec7"})
        == "0xdac17f958d2ee523a2206206994597c13d831ec7"
    )


def test_chain_allowed():
    assert _chain_allowed("USDT-ERC20", ["erc20"])
    assert not _chain_allowed("TRON", ["erc20"])
    assert _chain_allowed("", []) is True


def test_storage_okx_grant(tmp_path, postgres_dsn):
    db = tmp_path / "o.db"
    s = Storage(postgres_dsn)
    s.init_db()
    s.ensure_subscribers_table()
    s.subscriber_add_if_missing(99, default_plan="free")
    s.pay_wallet_set(99, "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    ok = s.crypto_payment_record_and_grant_pro(
        tx_hash="okx:dep:testdep",
        chat_id=99,
        from_wallet="0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        to_wallet="0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        value_raw=5_000_000,
        block_number=0,
    )
    assert ok
    assert s.subscriber_get(99)["plan"] == "pro"
