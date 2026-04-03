"""Gate API v4 签名单元测（离线）。"""
import hashlib
import hmac

from core.support.gateio_v4 import gateio_v4_sign_headers


def test_gateio_v4_sign_get_empty_body():
    empty_hash = hashlib.sha512().hexdigest()
    h = gateio_v4_sign_headers(
        "GET",
        "/api/v4/spot/accounts",
        "",
        None,
        "my_key",
        "my_secret",
        now=1000.0,
    )
    assert h["KEY"] == "my_key"
    assert h["Timestamp"] == "1000.0"
    s = "GET\n/api/v4/spot/accounts\n\n%s\n1000.0" % empty_hash
    want = hmac.new(
        b"my_secret",
        s.encode("utf-8"),
        hashlib.sha512,
    ).hexdigest()
    assert h["SIGN"] == want


def test_gateio_v4_sign_post_body():
    body = '{"a":1}'
    payload_hash = hashlib.sha512(body.encode()).hexdigest()
    h = gateio_v4_sign_headers(
        "POST",
        "/api/v4/spot/orders",
        "",
        body,
        "k",
        "s",
        now=42.0,
    )
    s = "POST\n/api/v4/spot/orders\n\n%s\n42.0" % payload_hash
    want = hmac.new(b"s", s.encode("utf-8"), hashlib.sha512).hexdigest()
    assert h["SIGN"] == want


def test_gateio_v4_sign_query():
    # query_string 须与请求 URL 的 query 一致（本库用排序后的 urlencode）
    empty_hash = hashlib.sha512().hexdigest()
    h = gateio_v4_sign_headers(
        "GET",
        "/api/v4/spot/orders",
        "currency_pair=BTC_USDT&status=open",
        None,
        "k",
        "s",
        now=1.0,
    )
    s = "GET\n/api/v4/spot/orders\ncurrency_pair=BTC_USDT&status=open\n%s\n1.0" % empty_hash
    want = hmac.new(b"s", s.encode("utf-8"), hashlib.sha512).hexdigest()
    assert h["SIGN"] == want
