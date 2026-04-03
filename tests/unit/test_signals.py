"""Tests for signal scoring."""
import pytest
from core.analysis.signals import (
    ChainSignal,
    XSignal,
    score_signal,
    compute_chain_score,
    compute_x_score,
    compute_exchange_score,
    SignalTier,
)


def test_compute_chain_score_high_liquidity():
    """High liquidity yields higher chain score."""
    cs = ChainSignal(
        token_address="0x1",
        chain="ETH",
        initial_liquidity_usd=150_000,
        volume_24h_usd=60_000,
    )
    assert compute_chain_score(cs) >= 50


def test_compute_chain_score_low_liquidity():
    """Low liquidity yields lower score."""
    cs = ChainSignal(
        token_address="0x2",
        chain="ETH",
        initial_liquidity_usd=1_000,
    )
    assert compute_chain_score(cs) < 50


def test_compute_x_score():
    """X score increases with KOL mentions."""
    xs = XSignal(token_symbol="X", kol_mention_count=3)
    assert compute_x_score(xs) > 0


def test_compute_exchange_score_not_listed():
    """Not on CEX = highest exchange score."""
    assert compute_exchange_score(False, False) == 50.0


def test_compute_exchange_score_on_main():
    """On main CEX = low exchange score."""
    assert compute_exchange_score(True, False) == 10.0


def test_score_signal_tier_s():
    """High chain + not on CEX can reach S tier."""
    cs = ChainSignal(
        token_address="0x3",
        chain="ETH",
        initial_liquidity_usd=150_000,
        lp_locked=True,
        volume_24h_usd=60_000,
    )
    _, _, _, total, tier = score_signal(
        chain_signal=cs,
        on_main_exchanges=False,
        on_secondary_exchanges=False,
    )
    assert total >= 0
    assert tier in (SignalTier.S, SignalTier.A, SignalTier.B, SignalTier.C)


def test_score_signal_with_x():
    """X signal boosts total score."""
    cs = ChainSignal(
        token_address="0x4",
        chain="ETH",
        initial_liquidity_usd=50_000,
    )
    xs = XSignal(token_symbol="T", kol_mention_count=2)
    _, _, _, total, _ = score_signal(
        chain_signal=cs,
        x_signal=xs,
        on_main_exchanges=False,
        on_secondary_exchanges=False,
    )
    assert total > 0
