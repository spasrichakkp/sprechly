from __future__ import annotations

from contextlib import asynccontextmanager
from redis.asyncio import Redis
from app.core.config import settings

_fake_redis_instance = None


@asynccontextmanager
async def redis_client():
    global _fake_redis_instance
    if (
        settings.REDIS_URL.startswith("memory://")
        or settings.REDIS_URL.startswith("fakeredis://")
        or not settings.REDIS_URL
    ):
        if _fake_redis_instance is None:
            import fakeredis.aioredis
            _fake_redis_instance = fakeredis.aioredis.FakeRedis(decode_responses=True)
        yield _fake_redis_instance
        return

    try:
        client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            yield client
        finally:
            await client.aclose()
    except Exception:
        if _fake_redis_instance is None:
            import fakeredis.aioredis
            _fake_redis_instance = fakeredis.aioredis.FakeRedis(decode_responses=True)
        yield _fake_redis_instance
