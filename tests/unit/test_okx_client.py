import base64
import hashlib
import hmac

import httpx
import pytest

from core.payments.okx_client import okx_private_get, okx_sign


def test_okx_sign_vector():
    """HMAC-SHA256 + Base64 matches manual computation."""
    secret = "secret"
    msg = "tsGET/path?a=1"
    mac = hmac.new(
        secret.encode(), msg.encode(), hashlib.sha256
    ).digest()
    expect = base64.b64encode(mac).decode()
    assert okx_sign(secret, msg) == expect


@pytest.mark.asyncio
async def test_okx_private_get_signature_sent(monkeypatch):
    """Request path + headers include OK-ACCESS-SIGN."""
    from core.payments import okx_client as mod

    monkeypatch.setattr(mod, "okx_iso_timestamp", lambda: "2020-01-01T00:00:00.000Z")

    captured: dict[str, str] = {}

    def handler(request):
        captured["path"] = str(request.url.path)
        captured["qs"] = str(request.url.query)
        captured["sign"] = request.headers.get("OK-ACCESS-SIGN", "")
        captured["key"] = request.headers.get("OK-ACCESS-KEY", "")
        return httpx.Response(200, json={"code": "0", "data": []})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        out = await okx_private_get(
            client,
            base_url="https://www.okx.com",
            api_key="k",
            secret_key="s",
            passphrase="p",
            path="/api/v5/asset/deposit-history",
            params={"ccy": "USDT", "state": "2"},
            simulated=False,
        )

    assert out == {"code": "0", "data": []}
    assert captured["path"] == "/api/v5/asset/deposit-history"
    assert "ccy=USDT" in captured["qs"]
    assert "state=2" in captured["qs"]
    expect_msg = (
        "2020-01-01T00:00:00.000Z"
        + "GET"
        + "/api/v5/asset/deposit-history?ccy=USDT&state=2"
        + ""
    )
    assert captured["sign"] == okx_sign("s", expect_msg)
    assert captured["key"] == "k"
