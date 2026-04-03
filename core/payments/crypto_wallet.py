"""Ethereum address helpers for USDT / ERC20 payment binding."""

from __future__ import annotations

import re

_ETH_ADDR_RE = re.compile(r"^0x([0-9a-fA-F]{40})$")


def normalize_eth_address(addr: str | None) -> str | None:
    """
    Return lower-case 0x + 40 hex, or None if not a valid Ethereum account address.
    """
    if not addr or not str(addr).strip():
        return None
    m = _ETH_ADDR_RE.match(str(addr).strip())
    if not m:
        return None
    return "0x" + m.group(1).lower()


def eth_topic_address(topic_hex: str) -> str | None:
    """Decode 32-byte padded topic (e.g. indexed address) to 0x + 40 hex lower."""
    if not topic_hex or not isinstance(topic_hex, str):
        return None
    t = topic_hex.strip().lower()
    if t.startswith("0x"):
        t = t[2:]
    if len(t) < 40:
        return None
    return "0x" + t[-40:]
