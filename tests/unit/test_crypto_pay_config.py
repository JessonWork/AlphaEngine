"""USDT / crypto payment display env (for /pay)."""

from core.foundation.config import get_config


def test_crypto_pay_defaults(monkeypatch):
    monkeypatch.delenv("SIGNALX_USDT_DEPOSIT_ADDRESS", raising=False)
    monkeypatch.delenv("SIGNALX_USDT_NETWORK", raising=False)
    monkeypatch.delenv("SIGNALX_CRYPTO_PAY_PROVIDER", raising=False)
    monkeypatch.delenv("SIGNALX_PAY_USDT_SOLANA", raising=False)
    monkeypatch.delenv("SIGNALX_PAY_POLYGON_SAME_AS_EVM", raising=False)
    c = get_config()
    assert c["usdt_deposit_address"] == ""
    assert c["usdt_network"] == ""
    assert c["crypto_pay_provider"] == ""
    assert c["pay_deposit_solana"] == ""
    assert c["pay_polygon_same_as_evm"] is False


def test_crypto_pay_from_env(monkeypatch):
    monkeypatch.setenv("SIGNALX_USDT_DEPOSIT_ADDRESS", "T_demo_address")
    monkeypatch.setenv("SIGNALX_USDT_NETWORK", "TRC20")
    monkeypatch.setenv("SIGNALX_CRYPTO_PAY_PROVIDER", "OKX")
    c = get_config()
    assert c["usdt_deposit_address"] == "T_demo_address"
    assert c["usdt_network"] == "TRC20"
    assert c["crypto_pay_provider"] == "OKX"


def test_crypto_pay_multi_chain(monkeypatch):
    monkeypatch.setenv("SIGNALX_PAY_USDT_SOLANA", "So11111111111111111111111111111111111111112")
    monkeypatch.setenv("SIGNALX_PAY_POLYGON_SAME_AS_EVM", "1")
    c = get_config()
    assert "So1111" in c["pay_deposit_solana"]
    assert c["pay_polygon_same_as_evm"] is True
