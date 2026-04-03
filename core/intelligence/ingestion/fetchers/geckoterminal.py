"""GeckoTerminal API fetcher for new DEX pools (zero cost, no API key)."""
from __future__ import annotations

import asyncio
import logging
from typing import List, Optional

import httpx

logger = logging.getLogger(__name__)

from ....analysis.signals import ChainSignal

BASE_URL = "https://api.geckoterminal.com/api/v2"
# Rate limit: ~10 calls/min; we poll eth + bsc = 2 calls per run
DEFAULT_NETWORKS = ["eth", "bsc"]
PAGE_SIZE = 20


class GeckoTerminalFetcher:
    """Fetch new pools from GeckoTerminal (Uniswap, PancakeSwap, etc.)."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        networks: Optional[List[str]] = None,
        page: int = 1,
    ):
        self.base_url = base_url.rstrip("/")
        self.networks = networks or DEFAULT_NETWORKS
        self.page = page

    def _extract_token_address(self, token_id: str, network: str) -> Optional[str]:
        """Extract token address from GeckoTerminal token id (e.g. eth_0x123... -> 0x123...)."""
        if not token_id or "_" not in token_id:
            return None
        parts = token_id.split("_", 1)
        if len(parts) == 2 and parts[1].startswith("0x"):
            return parts[1].lower()
        return None

    def _extract_symbol_from_name(self, name: str) -> Optional[str]:
        """Extract base token symbol from pool name (e.g. 'ALCH / WETH 0.05%' -> 'ALCH')."""
        if not name:
            return None
        # Format: "SYMBOL / WETH" or "SYMBOL / USDC"
        parts = name.split("/")
        if parts:
            return parts[0].strip().split()[0] if parts[0] else None
        return None

    def _chain_display(self, network_id: str) -> str:
        """Map network id to display chain (ETH, BSC)."""
        m = {"eth": "ETH", "bsc": "BSC"}
        return m.get(network_id.lower(), network_id.upper())

    def _parse_pool(self, pool: dict, network: str) -> Optional[ChainSignal]:
        """Parse a GeckoTerminal pool object into ChainSignal."""
        try:
            attrs = pool.get("attributes", {})
            relationships = pool.get("relationships", {})
            base_token = relationships.get("base_token", {}).get("data", {})
            dex_data = relationships.get("dex", {}).get("data", {})

            token_id = base_token.get("id", "")
            token_address = self._extract_token_address(token_id, network)
            if not token_address:
                return None

            reserve = attrs.get("reserve_in_usd")
            liquidity = float(reserve) if reserve is not None else 0.0

            vol = attrs.get("volume_usd")
            if isinstance(vol, dict):
                volume_24h = float(vol.get("h24", 0) or 0)
            else:
                volume_24h = float(vol or 0)

            txns = attrs.get("transactions", {})
            h24_txns = txns.get("h24", {}) if isinstance(txns, dict) else {}
            buyers = h24_txns.get("buyers", 0) or 0
            sellers = h24_txns.get("sellers", 0) or 0
            unique_wallets = int(buyers) + int(sellers)

            name = attrs.get("name", "")
            pool_created = attrs.get("pool_created_at")

            dex_id = dex_data.get("id", "")
            dex_name = dex_id.replace("_", " ") if dex_id else None

            return ChainSignal(
                token_address=token_address,
                chain=self._chain_display(network),
                symbol=self._extract_symbol_from_name(name),
                created_at=pool_created,
                initial_liquidity_usd=liquidity,
                lp_locked=False,  # GeckoTerminal doesn't provide this
                dex=dex_name,
                volume_24h_usd=volume_24h,
                unique_wallets_24h=unique_wallets,
                holder_count=0,
                holder_growth_1d=0.0,
                smart_money_buy_count=0,
                smart_money_addresses=[],
            )
        except (TypeError, ValueError, KeyError):
            return None

    async def fetch_new_pools(self) -> List[ChainSignal]:
        """Fetch new pools from all configured networks. Returns list of ChainSignal."""
        signals: List[ChainSignal] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for network in self.networks:
                url = f"{self.base_url}/networks/{network}/new_pools"
                params = {"page": self.page}
                try:
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                    data = resp.json()
                    pools = data.get("data", [])
                    for p in pools:
                        cs = self._parse_pool(p, network)
                        if cs:
                            signals.append(cs)
                except Exception as e:
                    logger.warning(
                        "GeckoTerminal new_pools failed for network=%s: %s",
                        network,
                        e,
                    )
                await asyncio.sleep(1)  # Rate limit: ~10/min
        return signals
