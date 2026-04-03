#!/usr/bin/env python3
"""一次性检查各数据源是否可拉取（需网络）。用法: uv run python scripts/smoke_data_sources.py"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# 保证可导入 core、harness（仓库根须在 path）
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# 与 core.cli 一致：先加载项目根 .env，便于检测到 APIFY_TOKEN 等
load_dotenv(Path(_ROOT) / ".env")
load_dotenv()

from core.intelligence.ingestion.fetchers.geckoterminal import GeckoTerminalFetcher
from core.intelligence.ingestion.scrapers.api_bybit import BybitAPIFetcher
from core.intelligence.ingestion.scrapers.binance import BinanceScraper
from core.intelligence.ingestion.scrapers.bitget import BitgetScraper
from core.intelligence.ingestion.scrapers.gateio import GateIOScraper
from core.intelligence.ingestion.scrapers.huobi import HuobiScraper
from core.intelligence.ingestion.scrapers.okx import OKXScraper
import httpx

from core.foundation.config import get_config
from core.support.gateio_v4 import gateio_v4_signed_get


async def _run() -> int:
    ok = True
    _cfg = get_config()
    scrapers: list[tuple[str, object]] = [
        ("Binance (CMS API)", BinanceScraper()),
        ("OKX", OKXScraper()),
        ("Bitget", BitgetScraper()),
        (
            "Gate.io",
            GateIOScraper(
                api_key=_cfg.get("gateio_api_key") or None,
                api_secret=_cfg.get("gateio_api_secret") or None,
            ),
        ),
        ("Huobi/HTX", HuobiScraper()),
    ]
    for name, sc in scrapers:
        try:
            items = await sc.fetch()  # type: ignore[union-attr]
            n = len(items)
            print(f"[OK] {name}: {n} item(s)")
            if n == 0:
                print(f"    WARN: 0 条，可能结构变更或暂无可解析链接")
                ok = False
        except Exception as e:
            print(f"[FAIL] {name}: {e}")
            ok = False

    gk = (_cfg.get("gateio_api_key") or "").strip()
    gs = (_cfg.get("gateio_api_secret") or "").strip()
    gbase = (_cfg.get("gateio_api_base") or "https://api.gateio.ws").strip().rstrip("/")
    if gk and gs:
        gpath = (
            (_cfg.get("gateio_api_test_path") or "spot/accounts").strip().strip("/")
        )
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=20.0) as hc:
                resp = await gateio_v4_signed_get(hc, gbase, gpath, gk, gs)
            resp.raise_for_status()
            body = resp.json()
            nrows = len(body) if isinstance(body, list) else 0
            print(
                f"[OK] Gate API v4 signed GET /{gpath} @ {gbase}: {nrows} row(s)"
            )
        except Exception as e:
            print(f"[FAIL] Gate API v4 signed: {e}")
            ok = False
    else:
        print("[SKIP] Gate API v4 signed（未配置 SIGNALX_GATEIO_API_KEY/SECRET）")

    try:
        b = BybitAPIFetcher()
        items = await b.fetch()
        print(f"[OK] Bybit API: {len(items)} item(s)")
        if len(items) == 0:
            ok = False
    except Exception as e:
        print(f"[FAIL] Bybit API: {e}")
        ok = False

    try:
        g = GeckoTerminalFetcher()
        pools = await g.fetch_new_pools()
        print(f"[OK] GeckoTerminal new_pools: {len(pools)} pool(s)")
        if len(pools) == 0:
            print("    WARN: 0 池，检查 API 或网络")
            ok = False
    except Exception as e:
        print(f"[FAIL] GeckoTerminal: {e}")
        ok = False

    token = (os.environ.get("APIFY_TOKEN") or "").strip()
    if token:
        try:
            from core.intelligence.ingestion.fetchers.apify_x import ApifyXFetcher

            kols = [u.strip() for u in (os.environ.get("KOL_USERNAMES") or "").split(",") if u.strip()][:2]
            if not kols:
                kols = ["cz_binance"]
            xf = ApifyXFetcher(token=token, usernames=kols, max_tweets_per_user=3)
            sigs = xf.fetch_x_signals()
            print(f"[OK] Apify X (sample {len(kols)} KOL): {len(sigs)} symbol signal(s)")
        except Exception as e:
            print(f"[FAIL] Apify X: {e}")
            ok = False
    else:
        print("[SKIP] Apify X (环境变量中无 APIFY_TOKEN；已写入 .env 时请从项目根执行本脚本)")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_run()))
