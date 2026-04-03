"""Phase 2: Chain + X signal models and scoring."""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, List, Optional

from ..features.registry import FeatureDefinition


class SignalTier(str, Enum):
    """Signal quality tiers for push prioritization."""

    S = "S"  # Golden, score >= 70
    A = "A"  # Alpha, score 50-69
    B = "B"  # Watch, score 35-49
    C = "C"  # Filtered, score < 35


@dataclass
class ChainSignal:
    """Chain-side signal: new token + liquidity + smart money."""

    token_address: str
    chain: str  # ETH | BSC
    symbol: Optional[str] = None
    created_at: Optional[str] = None
    initial_liquidity_usd: float = 0.0
    lp_locked: bool = False
    dex: Optional[str] = None  # uniswap, pancake, etc.
    volume_24h_usd: float = 0.0
    unique_wallets_24h: int = 0
    holder_count: int = 0
    holder_growth_1d: float = 0.0  # e.g. 1.2 = +20%
    smart_money_buy_count: int = 0
    smart_money_addresses: list[str] = field(default_factory=list)


@dataclass
class XSignal:
    """X (Twitter) signal: mentions, KOLs, growth."""

    token_symbol: Optional[str] = None
    token_address: Optional[str] = None
    kol_mention_count: int = 0
    official_mention: bool = False
    mention_7d_growth: float = 0.0  # e.g. 0.8 = +80%
    total_mentions_7d: int = 0


@dataclass
class ScoredSignal:
    """Fused signal with chain + X + exchange status + score."""

    token_address: str
    chain: str
    symbol: Optional[str] = None

    # Raw signals
    chain_signal: Optional[ChainSignal] = None
    x_signal: Optional[XSignal] = None

    # Exchange status (for cross-validation)
    on_main_exchanges: bool = False  # Binance/OKX/Bybit
    on_secondary_exchanges: bool = False

    # Scoring
    chain_score: float = 0.0  # 0-100
    x_score: float = 0.0  # 0-100
    exchange_score: float = 0.0  # 0-100
    total_score: float = 0.0  # weighted sum
    tier: SignalTier = SignalTier.C

    # Meta
    scored_at: Optional[str] = None
    dex_url: Optional[str] = None
    # 可选：链上管道 OKX 注册表特征（见 ``SIGNALX_CHAIN_OKX_FEATURES``）
    market_feature_extra: dict[str, Any] = field(default_factory=dict)
    feature_applied: tuple[FeatureDefinition, ...] = ()


# --- Scoring weights (configurable) ---
WEIGHT_CHAIN = 0.5
WEIGHT_X = 0.3
WEIGHT_EXCHANGE = 0.2

# Tier thresholds
THRESHOLD_S = 70.0
THRESHOLD_A = 50.0
THRESHOLD_B = 35.0


def _tier_from_total(total: float) -> SignalTier:
    if total >= THRESHOLD_S:
        return SignalTier.S
    if total >= THRESHOLD_A:
        return SignalTier.A
    if total >= THRESHOLD_B:
        return SignalTier.B
    return SignalTier.C


def _chain_okx_score_blend_weight() -> float:
    raw = (os.environ.get("SIGNALX_CHAIN_OKX_SCORE_WEIGHT") or "").strip()
    if not raw:
        return 0.0
    try:
        w = float(raw)
    except ValueError:
        return 0.0
    return max(0.0, min(0.20, w))


def chain_okx_blend_weight() -> float:
    """``SIGNALX_CHAIN_OKX_SCORE_WEIGHT`` 解析值（供管道写审计字段）。"""
    return _chain_okx_score_blend_weight()


def apply_chain_total_okx_blend(
    total: float,
    tier: SignalTier,
    *,
    okx_daily_return: float | None,
) -> tuple[float, SignalTier]:
    """
    在链上融合分（0–100）上以有界增量并入 OKX 日收益因子（与所级
    ``SIGNALX_ENGINE_OKX_SCORE_WEIGHT`` 同形，独立环境变量 ``SIGNALX_CHAIN_OKX_SCORE_WEIGHT``）。
    """
    w = _chain_okx_score_blend_weight()
    if (
        okx_daily_return is None
        or w <= 0.0
        or not math.isfinite(float(okx_daily_return))
    ):
        return round(float(total), 2), tier
    dr = float(okx_daily_return)
    f_okx = max(0.0, min(1.0, 0.5 + dr * 5.0))
    t_norm = max(0.0, min(1.0, float(total) / 100.0 + w * (f_okx - 0.5)))
    total_n = round(t_norm * 100.0, 2)
    return total_n, _tier_from_total(total_n)


def compute_chain_score(cs: ChainSignal) -> float:
    """Compute chain score 0-100 from ChainSignal."""
    score = 0.0
    if cs.initial_liquidity_usd > 0:
        score += 20
    if cs.initial_liquidity_usd >= 50_000:
        score += 20
    if cs.initial_liquidity_usd >= 100_000:
        score += 30
    if cs.lp_locked:
        score += 15
    if cs.smart_money_buy_count >= 1:
        score += 25
    if cs.volume_24h_usd > 50_000:
        score += 15
    if cs.holder_growth_1d >= 1.2:  # +20%
        score += 10
    return min(100.0, score)


def compute_x_score(xs: XSignal) -> float:
    """Compute X score 0-100 from XSignal."""
    score = 0.0
    if xs.kol_mention_count >= 1:
        score += 20
    if xs.kol_mention_count >= 2:
        score += 20
    if xs.kol_mention_count >= 4:
        score += 20
    if xs.official_mention:
        score += 30
    if xs.mention_7d_growth >= 0.5:  # +50%
        score += 20
    if xs.mention_7d_growth >= 1.0:  # +100%
        score += 20
    return min(100.0, score)


def compute_exchange_score(
    on_main: bool,
    on_secondary: bool,
) -> float:
    """Compute exchange score: not listed = highest potential."""
    if on_main:
        return 10.0  # Already on tier-1, confirmation only
    if on_secondary:
        return 30.0
    return 50.0  # Not yet on major CEX = alpha potential


def score_signal(
    chain_signal: Optional[ChainSignal] = None,
    x_signal: Optional[XSignal] = None,
    on_main_exchanges: bool = False,
    on_secondary_exchanges: bool = False,
    weight_chain: float = WEIGHT_CHAIN,
    weight_x: float = WEIGHT_X,
    weight_exchange: float = WEIGHT_EXCHANGE,
) -> tuple[float, float, float, float, SignalTier]:
    """
    Fuse signals and compute total score.
    Returns: (chain_score, x_score, exchange_score, total_score, tier)
    """
    chain_s = compute_chain_score(chain_signal) if chain_signal else 0.0
    x_s = compute_x_score(x_signal) if x_signal else 0.0
    ex_s = compute_exchange_score(on_main_exchanges, on_secondary_exchanges)

    total = chain_s * weight_chain + x_s * weight_x + ex_s * weight_exchange

    tier = _tier_from_total(total)

    return (chain_s, x_s, ex_s, total, tier)


def load_smart_money_addresses(
    config_dir: str = "config",
    filename: str = "smart_money_addresses.json",
) -> List[str]:
    """
    Load Smart Money addresses from JSON config.
    Returns list of lowercase addresses for the given chain(s).
    """
    path = Path(config_dir) / filename
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        addrs = data.get("addresses", [])
        return [
            a["address"].lower()
            for a in addrs
            if isinstance(a, dict) and a.get("address")
        ]
    except Exception:
        return []
