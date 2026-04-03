"""
Gate API v4 签名实网探测（需密钥与网络）。

未配置 ``SIGNALX_GATEIO_API_KEY`` / ``SECRET`` 时 skip。

**默认不跑实网**（避免无效密钥拖挂全量 pytest）；显式开启后再测签名与账户接口::

    ALPHAENGINE_RUN_GATEIO_API=1 uv run python -m pytest tests/integration/test_gateio_api_v4.py -v

执行前会加载项目根 ``.env``；模拟盘请同时设置 ``SIGNALX_GATEIO_API_BASE`` 与 ``SIGNALX_GATEIO_API_TEST_PATH``。
"""
from __future__ import annotations

import os
from pathlib import Path

import httpx
import pytest
from dotenv import load_dotenv

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.gateio_api,
]

_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")
load_dotenv()


def _have_gate_credentials() -> bool:
    k = (os.environ.get("SIGNALX_GATEIO_API_KEY") or "").strip()
    s = (os.environ.get("SIGNALX_GATEIO_API_SECRET") or "").strip()
    return bool(k and s)


def _gateio_integration_enabled() -> bool:
    v = (os.environ.get("ALPHAENGINE_RUN_GATEIO_API") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


@pytest.mark.skipif(
    not _gateio_integration_enabled(),
    reason="实网 Gate 签名测须设置 ALPHAENGINE_RUN_GATEIO_API=1",
)
@pytest.mark.skipif(
    not _have_gate_credentials(),
    reason="未设置 SIGNALX_GATEIO_API_KEY / SIGNALX_GATEIO_API_SECRET",
)
async def test_gateio_v4_signed_spot_accounts():
    from core.foundation.config import get_config
    from core.support.gateio_v4 import gateio_v4_signed_get

    cfg = get_config()
    key = (cfg.get("gateio_api_key") or "").strip()
    secret = (cfg.get("gateio_api_secret") or "").strip()
    base = (cfg.get("gateio_api_base") or "https://api.gateio.ws").strip().rstrip(
        "/"
    )
    path = (cfg.get("gateio_api_test_path") or "spot/accounts").strip().strip("/")
    assert key and secret
    async with httpx.AsyncClient(follow_redirects=True, timeout=25.0) as client:
        r = await gateio_v4_signed_get(client, base, path, key, secret)
    assert r.status_code == 200, (
        f"HTTP {r.status_code} body[:400]={r.text[:400]!r}\n"
        "请确认：① 密钥有效且权限含对应产品线读取；② ``SIGNALX_GATEIO_API_BASE`` 与密钥环境一致；"
        "③ ``SIGNALX_GATEIO_API_TEST_PATH``（默认 spot/accounts）与 BASE 匹配，"
        "合约测试网示例 path：futures/usdt/accounts。"
    )
    data = r.json()
    assert isinstance(data, (list, dict)), type(data)
