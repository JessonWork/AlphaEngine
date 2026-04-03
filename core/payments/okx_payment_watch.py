"""
Poll OKX funding deposit history; match ``from`` address to /bind_wallet.

Requires OKX API key (read funding / deposit). Demo trading does not support
real deposits — use production keys for live USDT.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from ..support.app_background import track_background_task
from .crypto_wallet import normalize_eth_address
from .okx_client import okx_private_get
from ..intelligence.storage import Storage

logger = logging.getLogger(__name__)


def _cfg_truthy(val: bool | str | None) -> bool:
    if val is True:
        return True
    if val is False or val is None:
        return False
    return str(val).strip().lower() in ("1", "true", "yes", "on")


def _credit_key_from_row(row: dict[str, Any]) -> str | None:
    dep = row.get("depId") or row.get("depid")
    if dep is not None and str(dep).strip() != "":
        return f"okx:dep:{str(dep).strip()}".lower()
    tx = row.get("txId") or row.get("txid")
    if tx is not None and str(tx).strip() != "":
        return f"okx:tx:{str(tx).strip()}".lower()
    return None


def _row_from_address(row: dict[str, Any]) -> str | None:
    raw = (
        row.get("from")
        or row.get("fromAddr")
        or row.get("fromAddress")
        or ""
    )
    if isinstance(raw, str):
        return normalize_eth_address(raw.strip())
    return None


def _row_to_address(row: dict[str, Any]) -> str | None:
    raw = row.get("to") or row.get("toAddr") or row.get("toAddress") or ""
    if isinstance(raw, str):
        return normalize_eth_address(raw.strip())
    return None


def _chain_allowed(chain_raw: str, allow_tokens: list[str]) -> bool:
    if not allow_tokens:
        return True
    c = (chain_raw or "").strip().lower()
    if not c:
        return False
    for tok in allow_tokens:
        t = tok.strip().lower()
        if t and t in c:
            return True
    return False


async def _okx_deposit_loop(
    *,
    storage: Storage,
    cfg: dict[str, Any],
    tg_bot,
) -> None:
    base_url = (cfg.get("okx_api_base") or "https://www.okx.com").strip().rstrip(
        "/"
    )
    api_key = (cfg.get("okx_api_key") or "").strip()
    secret = (cfg.get("okx_secret_key") or "").strip()
    passphrase = (cfg.get("okx_passphrase") or "").strip()
    simulated = _cfg_truthy(cfg.get("okx_simulated"))
    ccy = (cfg.get("okx_deposit_ccy") or "USDT").strip().upper()
    chain_csv = (cfg.get("okx_deposit_chain_filter") or "").strip()
    allow_chains = [
        x.strip() for x in chain_csv.split(",") if x.strip()
    ]
    dep_cfg_norm = normalize_eth_address(
        (cfg.get("usdt_deposit_address") or "").strip()
    )

    try:
        min_usdt = float(cfg.get("payment_min_usdt") or 1)
    except (TypeError, ValueError):
        min_usdt = 1.0
    try:
        poll_sec = max(15.0, float(cfg.get("okx_poll_seconds") or 45))
    except (TypeError, ValueError):
        poll_sec = 45.0
    extra_q: dict[str, Any] = {}
    chain_param = (cfg.get("okx_deposit_query_chain") or "").strip()
    if chain_param:
        extra_q["chain"] = chain_param

    async with httpx.AsyncClient() as client:
        while True:
            try:
                try:
                    lim = int(cfg.get("okx_deposit_limit") or 100)
                except (TypeError, ValueError):
                    lim = 100
                lim = max(1, min(100, lim))
                params: dict[str, Any] = {
                    "ccy": ccy,
                    "state": "2",
                    "limit": str(lim),
                }
                params.update(extra_q)
                data = await okx_private_get(
                    client,
                    base_url=base_url,
                    api_key=api_key,
                    secret_key=secret,
                    passphrase=passphrase,
                    path="/api/v5/asset/deposit-history",
                    params=params,
                    simulated=simulated,
                )
                code = str(data.get("code", ""))
                if code != "0":
                    logger.warning(
                        "OKX deposit-history API code=%s msg=%s",
                        data.get("code"),
                        data.get("msg"),
                    )
                    await asyncio.sleep(poll_sec)
                    continue

                rows = data.get("data")
                if not isinstance(rows, list):
                    rows = []

                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    ck = _credit_key_from_row(row)
                    if not ck:
                        continue
                    if storage.crypto_payment_tx_seen(ck):
                        continue

                    tx_raw = str(
                        row.get("txId") or row.get("txid") or ""
                    ).strip()
                    if (
                        tx_raw.startswith("0x")
                        and len(tx_raw) == 66
                        and storage.crypto_payment_tx_seen(tx_raw.lower())
                    ):
                        continue

                    try:
                        amt = float(row.get("amt") or 0)
                    except (TypeError, ValueError):
                        continue
                    if amt + 1e-12 < min_usdt:
                        continue

                    ch = str(row.get("chain") or "")
                    if not _chain_allowed(ch, allow_chains):
                        continue

                    from_norm = _row_from_address(row)
                    if not from_norm:
                        logger.debug(
                            "OKX deposit %s: no from address, skip (need ERC20 from)",
                            ck,
                        )
                        continue

                    to_norm = _row_to_address(row)
                    if dep_cfg_norm and to_norm and to_norm != dep_cfg_norm:
                        continue

                    chat_id = storage.pay_wallet_chat_for(from_norm)
                    if chat_id is None:
                        continue

                    value_raw = int(round(amt * 1_000_000))
                    to_store = to_norm or dep_cfg_norm or "okx:deposit"
                    ok = storage.crypto_payment_record_and_grant_pro(
                        tx_hash=ck,
                        chat_id=chat_id,
                        from_wallet=from_norm,
                        to_wallet=to_store,
                        value_raw=value_raw,
                        block_number=0,
                    )
                    if ok:
                        msg = (
                            f"✅ OKX 充值到账 **{amt:g} {ccy}**（门槛已满足），"
                            "已为你开通 **Pro**。"
                            f"\n记录: `{ck}`"
                        )
                        try:
                            await tg_bot.send_message(
                                chat_id=chat_id,
                                text=msg,
                                parse_mode="Markdown",
                            )
                        except Exception as send_exc:
                            logger.warning(
                                "OKX payment: notify chat_id=%s failed: %s",
                                chat_id,
                                send_exc,
                            )
                        logger.info(
                            "OKX deposit matched: chat_id=%s key=%s amt=%s",
                            chat_id,
                            ck,
                            amt,
                        )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("OKX deposit watch loop error")
            await asyncio.sleep(poll_sec)


def start_okx_deposit_watcher(
    application,
    storage: Storage,
    cfg: dict[str, Any],
) -> None:
    if not _cfg_truthy(cfg.get("okx_deposit_watch_enabled")):
        return
    api_key = (cfg.get("okx_api_key") or "").strip()
    secret = (cfg.get("okx_secret_key") or "").strip()
    passphrase = (cfg.get("okx_passphrase") or "").strip()
    if not api_key or not secret or not passphrase:
        logger.warning(
            "SIGNALX_OKX_DEPOSIT_WATCH=1 but OKX API secrets incomplete; skip"
        )
        return

    async def runner():
        await _okx_deposit_loop(storage=storage, cfg=cfg, tg_bot=application.bot)

    logger.info("Starting OKX deposit-history watcher (ccy=%s)", cfg.get("okx_deposit_ccy"))
    track_background_task(application, asyncio.create_task(runner()))
