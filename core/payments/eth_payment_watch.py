"""
ERC20 USDT incoming watcher: match Transfer to deposit address with bound wallets.

Requires a standard 0x deposit address + JSON-RPC (e.g. Infura). Single shared
deposit address cannot identify Telegram users without /bind_wallet first.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from ..support.app_background import track_background_task
from .crypto_wallet import eth_topic_address, normalize_eth_address
from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)

# keccak256("Transfer(address,address,uint256)")
TRANSFER_TOPIC0 = (
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
)

# Ethereum mainnet USDT
DEFAULT_USDT_CONTRACT = "0xdac17f958d2ee523a2206206994597c13d831ec7"


def _cfg_truthy(val: bool | str | None) -> bool:
    if val is True:
        return True
    if val is False or val is None:
        return False
    return str(val).strip().lower() in ("1", "true", "yes", "on")

META_LAST_BLOCK = "eth_payment_last_scanned_block"


def _hex_int(x: str | int) -> str:
    if isinstance(x, int):
        return hex(x)
    if isinstance(x, str) and x.startswith("0x"):
        return x
    return hex(int(x))


def _addr_to_topic32(addr_lower: str) -> str:
    """ERC-20 Transfer topic for indexed `to` address (32-byte left-padded)."""
    if not addr_lower.startswith("0x") or len(addr_lower) != 42:
        raise ValueError("bad address")
    return "0x" + ("0" * 24) + addr_lower[2:]


def parse_transfer_value_usdt6(data_hex: str) -> int:
    """USDT uses 6 decimals on Ethereum mainnet."""
    if not data_hex or not str(data_hex).strip():
        return 0
    h = str(data_hex).strip()
    if h.startswith("0x"):
        h = h[2:]
    return int(h, 16)


async def _rpc(
    client: httpx.AsyncClient, url: str, method: str, params: list[Any]
) -> Any:
    r = await client.post(
        url,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        timeout=60.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("error"):
        raise RuntimeError(str(body["error"]))
    return body.get("result")


async def _eth_watch_loop(
    *,
    rpc_url: str,
    usdt_contract: str,
    deposit_norm: str,
    deposit_topic: str,
    storage: Storage,
    cfg: dict[str, Any],
    tg_bot,
) -> None:
    try:
        min_usdt = float(cfg.get("payment_min_usdt") or 1)
    except (TypeError, ValueError):
        min_usdt = 1.0
    min_units = int(max(0.0, min_usdt) * 1_000_000)  # USDT 6 decimals
    if min_units < 1:
        min_units = 1
    try:
        confirmations = max(1, int(cfg.get("payment_confirmations") or 12))
    except (TypeError, ValueError):
        confirmations = 12
    try:
        chunk = max(100, min(8000, int(cfg.get("payment_block_chunk") or 2000)))
    except (TypeError, ValueError):
        chunk = 2000
    try:
        poll_sec = max(5.0, float(cfg.get("payment_poll_seconds") or 25))
    except (TypeError, ValueError):
        poll_sec = 25.0
    try:
        lookback = max(10, int(cfg.get("payment_lookback_blocks") or 2000))
    except (TypeError, ValueError):
        lookback = 2000

    contract = (usdt_contract or DEFAULT_USDT_CONTRACT).strip().lower()
    if not contract.startswith("0x"):
        contract = "0x" + contract

    async with httpx.AsyncClient() as client:
        while True:
            try:
                tip_hex = await _rpc(client, rpc_url, "eth_blockNumber", [])
                tip = int(tip_hex, 16)
                safe = tip - confirmations
                raw_meta = storage.get_bot_meta(META_LAST_BLOCK)
                if raw_meta is None or not str(raw_meta).strip():
                    start = max(0, tip - lookback)
                    storage.set_bot_meta(META_LAST_BLOCK, str(start))
                    logger.info(
                        "payment watch: initialized last_scanned=%s (tip=%s)",
                        start,
                        tip,
                    )
                    await asyncio.sleep(poll_sec)
                    continue

                last = int(str(raw_meta).strip())
                if safe <= last:
                    await asyncio.sleep(poll_sec)
                    continue

                from_b = last + 1
                to_b = min(safe, from_b + chunk - 1)

                topics = [TRANSFER_TOPIC0, None, deposit_topic]
                filt: dict[str, Any] = {
                    "fromBlock": _hex_int(from_b),
                    "toBlock": _hex_int(to_b),
                    "address": contract,
                    "topics": topics,
                }
                logs = await _rpc(client, rpc_url, "eth_getLogs", [filt])
                if not isinstance(logs, list):
                    logs = []

                for lg in logs:
                    txh = lg.get("transactionHash")
                    if isinstance(txh, str):
                        txh = txh.lower()
                    else:
                        continue
                    if storage.crypto_payment_tx_seen(txh):
                        continue

                    th_topics = lg.get("topics") or []
                    if len(th_topics) < 3:
                        continue
                    from_a = eth_topic_address(th_topics[1])
                    if not from_a:
                        continue
                    value_raw = parse_transfer_value_usdt6(lg.get("data") or "0x")
                    if value_raw < min_units:
                        continue

                    chat_id = storage.pay_wallet_chat_for(from_a)
                    if chat_id is None:
                        continue

                    bn_hex = lg.get("blockNumber")
                    block_number = int(bn_hex, 16) if isinstance(bn_hex, str) else 0

                    ok = storage.crypto_payment_record_and_grant_pro(
                        tx_hash=txh,
                        chat_id=chat_id,
                        from_wallet=from_a,
                        to_wallet=deposit_norm,
                        value_raw=value_raw,
                        block_number=block_number,
                    )
                    if ok:
                        usdt = value_raw / 1_000_000
                        msg = (
                            f"✅ 已收到 {usdt:.6g} USDT（≥ 门槛），已为你开通 **Pro**。"
                            f"\n交易: `{txh}`"
                        )
                        try:
                            await tg_bot.send_message(
                                chat_id=chat_id, text=msg, parse_mode="Markdown"
                            )
                        except Exception as send_exc:
                            logger.warning(
                                "payment watch: could not notify chat_id=%s: %s",
                                chat_id,
                                send_exc,
                            )
                        logger.info(
                            "payment watch: granted pro chat_id=%s tx=%s amount_usdt=%s",
                            chat_id,
                            txh,
                            usdt,
                        )

                storage.set_bot_meta(META_LAST_BLOCK, str(to_b))
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("payment watch: loop error")
            await asyncio.sleep(poll_sec)


def start_eth_payment_watcher(
    application,
    storage: Storage,
    cfg: dict[str, Any],
) -> None:
    """
    Fire-and-forget background task on the running PTB event loop.
    No-op if disabled or misconfigured.
    """
    watch_flag = _cfg_truthy(cfg.get("payment_watch_enabled"))
    rpc_url = (cfg.get("eth_rpc_url") or "").strip()
    dep = normalize_eth_address(cfg.get("usdt_deposit_address") or "")

    if not watch_flag:
        return
    if not rpc_url:
        logger.warning(
            "SIGNALX_PAYMENT_WATCH=1 but SIGNALX_ETH_RPC_URL empty; skip watcher"
        )
        return
    if not dep:
        logger.warning(
            "payment watch: SIGNALX_USDT_DEPOSIT_ADDRESS is not a valid 0x address; "
            "ERC20 listener disabled (/pay may still show OKX copy text)"
        )
        return

    try:
        dep_topic = _addr_to_topic32(dep)
    except ValueError:
        logger.warning("payment watch: bad deposit address")
        return

    raw_contract = (cfg.get("payment_usdt_contract") or "").strip().lower()
    usdt_contract = (
        raw_contract if raw_contract else DEFAULT_USDT_CONTRACT
    )

    async def runner():
        await _eth_watch_loop(
            rpc_url=rpc_url,
            usdt_contract=usdt_contract,
            deposit_norm=dep,
            deposit_topic=dep_topic,
            storage=storage,
            cfg=cfg,
            tg_bot=application.bot,
        )

    safe_rpc = rpc_url.split("?")[0]
    logger.info(
        "Starting ERC20 USDT payment watcher (RPC host=%s, deposit=%s…)",
        safe_rpc[:48],
        dep[:10],
    )
    track_background_task(application, asyncio.create_task(runner()))
