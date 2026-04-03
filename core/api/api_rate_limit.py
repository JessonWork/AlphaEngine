"""API rate limit: process-local or Redis sliding 60s window (multi-worker safe)."""
from __future__ import annotations

import hashlib
import logging
import threading
import time
import uuid
from typing import Any

logger = logging.getLogger(__name__)

# 原子：清理过期时间戳 → 计数 → 未超限则 ZADD 并 EXPIRE
_REDIS_SLIDING_LUA = """
local cutoff = tonumber(ARGV[1])
local now = tonumber(ARGV[2])
local maxr = tonumber(ARGV[3])
local member = ARGV[4]
local ttl = tonumber(ARGV[5])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', cutoff)
local n = redis.call('ZCARD', KEYS[1])
if tonumber(n) >= maxr then
  return 0
end
redis.call('ZADD', KEYS[1], now, member)
redis.call('EXPIRE', KEYS[1], ttl)
return 1
"""


def _sha_fp(s: str) -> str:
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()


class PerMinuteRateLimiter:
    """单进程内：同一逻辑键每分钟最多 max_requests 次（单调时钟滑动窗）。"""

    __slots__ = ("_max", "_lock", "_by_key")

    def __init__(self, max_requests: int):
        self._max = max(max_requests, 1)
        self._lock = threading.Lock()
        self._by_key: dict[str, list[float]] = {}

    @staticmethod
    def _fingerprint(token: str) -> str:
        return _sha_fp(token)

    def allow(self, token: str) -> bool:
        if not token:
            return False
        fp = self._fingerprint(token)
        now = time.monotonic()
        window = 60.0
        cutoff = now - window
        with self._lock:
            lst = self._by_key.setdefault(fp, [])
            while lst and lst[0] < cutoff:
                lst.pop(0)
            if len(lst) >= self._max:
                return False
            lst.append(now)
            return True


class RedisSlidingWindowLimiter:
    """
    多 worker 共享 Redis：ZSET 存最近 60s 内请求时间戳（UTC unix 秒，带小数），
    与 PerMinuteRateLimiter 一样「每分钟最多 N 次」的滑动语义。
    """

    __slots__ = ("_client", "_prefix", "_max", "_window")

    def __init__(self, client: Any, key_prefix: str, max_requests: int):
        self._client = client
        p = (key_prefix or "alphaengine:rl").strip().rstrip(":")
        self._prefix = p
        self._max = max(int(max_requests), 1)
        self._window = 60.0

    def allow(self, token: str) -> bool:
        if not token:
            return False
        rkey = f"{self._prefix}:{_sha_fp(token)}"
        now = time.time()
        cutoff = now - self._window
        member = f"{now:.9f}:{uuid.uuid4().hex}"
        ttl = int(self._window) + 5
        try:
            ok = int(
                self._client.eval(
                    _REDIS_SLIDING_LUA,
                    1,
                    rkey,
                    str(cutoff),
                    str(now),
                    str(self._max),
                    member,
                    str(ttl),
                )
            )
            return ok == 1
        except Exception as e:
            logger.warning("Redis rate limit eval failed (fail-closed): %s", e)
            return False


def try_connect_redis(url: str) -> Any | None:
    """创建并 ping；失败返回 None。"""
    try:
        import redis
    except ImportError:
        logger.warning(
            "SIGNALX_API_REDIS_URL is set but package 'redis' is not installed; "
            "install with: uv sync (dev) or pip install 'alphaengine[redis]'"
        )
        return None
    u = (url or "").strip()
    if not u:
        return None
    try:
        client = redis.Redis.from_url(
            u,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
        )
        client.ping()
        return client
    except Exception as e:
        logger.warning("Redis rate limit unavailable (%s); using in-memory limiter", e)
        return None


def make_limiter_pair(
    rpm_key: int,
    rpm_ip: int,
    *,
    redis_url: str | None = None,
    key_prefix: str = "alphaengine:api:rl",
) -> tuple[
    PerMinuteRateLimiter | RedisSlidingWindowLimiter | None,
    PerMinuteRateLimiter | RedisSlidingWindowLimiter | None,
    Any | None,
]:
    """
    若提供 redis_url 且至少一项 rpm>0，则尝试 Redis；否则或失败则用内存限流。
    返回 (key_limiter, ip_limiter, redis_client_or_none)；调用方须在应用退出时 client.close()。
    """
    rpm_key = max(0, min(10_000, int(rpm_key)))
    rpm_ip = max(0, min(10_000, int(rpm_ip)))
    base = (key_prefix or "alphaengine:api:rl").strip().rstrip(":")

    client: Any | None = None
    if (redis_url or "").strip() and (rpm_key > 0 or rpm_ip > 0):
        client = try_connect_redis(redis_url.strip())

    def _one(rpm: int, slot: str) -> PerMinuteRateLimiter | RedisSlidingWindowLimiter | None:
        if rpm <= 0:
            return None
        if client is not None:
            return RedisSlidingWindowLimiter(client, f"{base}:{slot}", rpm)
        return PerMinuteRateLimiter(rpm)

    return _one(rpm_key, "v1key"), _one(rpm_ip, "v1ip"), client
