"""Redis cache and coordination abstraction with in-memory fallback for tests/dev."""

from __future__ import annotations

import json
import time
from typing import Any

import redis.asyncio as aioredis

from research_engine.core.config import Settings, get_settings


class InMemoryCache:
    """Thread/async-safe in-memory TTL cache when Redis is unavailable."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    async def get(self, key: str) -> str | None:
        item = self._store.get(key)
        if not item:
            return None
        val, expires_at = item
        if expires_at is not None and time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return val

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        expires_at = (time.monotonic() + ttl_seconds) if ttl_seconds else None
        self._store[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def incr(self, key: str, ttl_seconds: int | None = None) -> int:
        raw = await self.get(key)
        val = int(raw) + 1 if raw is not None else 1
        await self.set(key, str(val), ttl_seconds=ttl_seconds)
        return val

    async def ping(self) -> bool:
        return True

    async def close(self) -> None:
        self._store.clear()


class RedisCache:
    """Async Redis client wrapper with JSON helpers."""

    def __init__(self, url: str) -> None:
        self._client = aioredis.from_url(url, decode_responses=True)

    async def get(self, key: str) -> str | None:
        val = await self._client.get(key)
        return val.decode("utf-8") if isinstance(val, bytes) else val

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        await self._client.set(key, value, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def incr(self, key: str, ttl_seconds: int | None = None) -> int:
        val = await self._client.incr(key)
        if ttl_seconds and val == 1:
            await self._client.expire(key, ttl_seconds)
        return int(val)

    async def ping(self) -> bool:
        try:
            return bool(await self._client.ping())
        except Exception:
            return False

    async def close(self) -> None:
        await self._client.aclose()


async def get_json(cache: InMemoryCache | RedisCache, key: str) -> Any | None:
    raw = await cache.get(key)
    return json.loads(raw) if raw is not None else None


async def set_json(
    cache: InMemoryCache | RedisCache, key: str, value: Any, ttl_seconds: int | None = None
) -> None:
    await cache.set(key, json.dumps(value), ttl_seconds=ttl_seconds)


def build_cache(settings: Settings | None = None) -> InMemoryCache | RedisCache:
    cfg = settings or get_settings()
    if cfg.redis_url and cfg.app_env != "test":
        return RedisCache(cfg.redis_url)
    return InMemoryCache()
