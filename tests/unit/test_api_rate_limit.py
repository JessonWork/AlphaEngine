from unittest.mock import MagicMock

from core.api.api_rate_limit import (
    PerMinuteRateLimiter,
    RedisSlidingWindowLimiter,
    make_limiter_pair,
)


def test_per_minute_limiter_allows_under_cap():
    lim = PerMinuteRateLimiter(3)
    assert lim.allow("secret-a") is True
    assert lim.allow("secret-a") is True
    assert lim.allow("secret-a") is True
    assert lim.allow("secret-a") is False


def test_per_minute_limiter_independent_keys():
    lim = PerMinuteRateLimiter(1)
    assert lim.allow("key-one") is True
    assert lim.allow("key-one") is False
    assert lim.allow("key-two") is True


def test_redis_sliding_limiter_uses_eval():
    mock_r = MagicMock()
    mock_r.eval = MagicMock(return_value=1)
    lim = RedisSlidingWindowLimiter(mock_r, "pfx", 2)
    assert lim.allow("tok") is True
    assert mock_r.eval.called
    mock_r.eval.return_value = 0
    assert lim.allow("tok") is False


def test_make_limiter_pair_falls_back_without_redis_url():
    k, i, c = make_limiter_pair(2, 0, redis_url=None)
    assert c is None
    assert k is not None
    assert k.allow("a") and k.allow("a") and not k.allow("a")
    assert i is None


def test_make_limiter_pair_invalid_redis_url_uses_memory():
    k, i, c = make_limiter_pair(1, 0, redis_url="redis://127.0.0.1:17999/0")
    assert c is None
    assert k is not None
    assert isinstance(k, PerMinuteRateLimiter)
