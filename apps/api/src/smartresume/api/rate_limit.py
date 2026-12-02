"""Sliding-window IP rate limiting (pooled Redis backend with automatic in-memory fallback)."""

from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings

_MEM_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_REDIS_CLIENTS: dict[str, Any] = {}


def reset_in_memory_rate_limits() -> None:
    """Clear in-memory sliding-window buckets (used by unit tests)."""
    _MEM_BUCKETS.clear()


async def close_rate_limit_redis() -> None:
    """Close pooled Redis clients cleanly on application shutdown."""
    clients = list(_REDIS_CLIENTS.values())
    _REDIS_CLIENTS.clear()
    for client in clients:
        try:
            await client.aclose()
        except Exception:
            pass


def _client_ip(request: Request) -> str:
    """Resolve client IP safely behind Cloudflare / Nginx without trusting spoofable leftmost XFF."""
    cf_ip = request.headers.get("cf-connecting-ip", "").strip()
    if cf_ip:
        return cf_ip
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-1]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _get_redis_client(redis_url: str) -> Any:
    client = _REDIS_CLIENTS.get(redis_url)
    if client is None:
        import redis.asyncio as aioredis

        client = aioredis.from_url(
            redis_url,
            socket_connect_timeout=1.0,
            socket_timeout=1.0,
            max_connections=32,
        )
        _REDIS_CLIENTS[redis_url] = client
    return client


async def _check_redis_limit(redis_url: str, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    now = time.time()
    cutoff = now - window_seconds
    member = f"{now:.6f}:{uuid.uuid4().hex[:8]}"
    client = _get_redis_client(redis_url)
    pipe = client.pipeline()
    pipe.zremrangebyscore(key, 0, cutoff)
    pipe.zcard(key)
    pipe.zadd(key, {member: now})
    pipe.expire(key, window_seconds + 5)
    results = await pipe.execute()
    current_count = int(results[1])
    if current_count >= limit:
        oldest = await client.zrange(key, 0, 0, withscores=True)
        retry_after = max(1, int(window_seconds - (now - oldest[0][1]))) if oldest else window_seconds
        return False, retry_after
    return True, 0


def _check_memory_limit(key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    now = time.time()
    cutoff = now - window_seconds
    bucket = _MEM_BUCKETS[key]
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        retry_after = max(1, int(window_seconds - (now - bucket[0])))
        return False, retry_after
    bucket.append(now)
    return True, 0


def rate_limit(
    bucket: str,
    *,
    limit: int,
    window_seconds: int = 60,
) -> Callable:
    """FastAPI dependency enforcing sliding-window per-IP rate limits."""

    async def _dependency(
        request: Request,
        cfg: Settings = Depends(get_app_settings),
    ) -> None:
        ip = _client_ip(request)
        key = f"sr:rl:{bucket}:{ip}"
        allowed = True
        retry_after = window_seconds

        if cfg.app_env != "test" and cfg.redis_url:
            try:
                allowed, retry_after = await _check_redis_limit(cfg.redis_url, key, limit, window_seconds)
            except Exception:
                allowed, retry_after = _check_memory_limit(key, limit, window_seconds)
        else:
            allowed, retry_after = _check_memory_limit(key, limit, window_seconds)

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many requests. Please retry in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency
