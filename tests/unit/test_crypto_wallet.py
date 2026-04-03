from core.payments.crypto_wallet import eth_topic_address, normalize_eth_address


def test_normalize_eth_address_ok():
    assert (
        normalize_eth_address("0xdAC17F958D2ee523a2206206994597C13D831ec7")
        == "0xdac17f958d2ee523a2206206994597c13d831ec7"
    )


def test_normalize_eth_address_bad():
    assert normalize_eth_address("") is None
    assert normalize_eth_address("0x123") is None
    assert normalize_eth_address("XKdead") is None


def test_eth_topic_address():
    t = (
        "0x000000000000000000000000dac17f958d2ee523a2206206994597c13d831ec7"
    )
    assert eth_topic_address(t) == "0xdac17f958d2ee523a2206206994597c13d831ec7"
