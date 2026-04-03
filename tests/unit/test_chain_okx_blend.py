from core.analysis.signals.scoring import (
    SignalTier,
    apply_chain_total_okx_blend,
)


def test_chain_blend_noop_when_weight_zero(monkeypatch):
    monkeypatch.delenv("SIGNALX_CHAIN_OKX_SCORE_WEIGHT", raising=False)
    t, tier = apply_chain_total_okx_blend(
        55.0, SignalTier.A, okx_daily_return=0.2
    )
    assert t == 55.0
    assert tier == SignalTier.A


def test_chain_blend_bumps_total(monkeypatch):
    monkeypatch.setenv("SIGNALX_CHAIN_OKX_SCORE_WEIGHT", "0.1")
    t, tier = apply_chain_total_okx_blend(
        50.0, SignalTier.B, okx_daily_return=0.1
    )
    assert t > 50.0
    assert isinstance(tier, SignalTier)
