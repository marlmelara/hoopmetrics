import logging
from typing import Any, cast

import redis.asyncio as redis

from app.config import settings

logger = logging.getLogger(__name__)

# redis.asyncio manages its own internal connection pool.
# decode_responses=True means we get str back instead of bytes,
# which avoids manual .decode() on every cache read.
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)


async def cache_get(key: str) -> str | None:
    """Fetch a cached value. Returns None on miss or Redis failure."""
    try:
        # redis-py's stubs say bytes | str because they can't see that
        # decode_responses=True guarantees str — cast documents that invariant.
        return cast("str | None", await redis_client.get(key))
    except redis.RedisError:
        logger.warning("Redis read failed for key=%s", key, exc_info=True)
        return None


async def cache_set(key: str, value: Any, ttl: int = settings.CACHE_TTL_SHORT) -> None:
    """Store a value with a TTL. Silently fails if Redis is down —
    the app degrades to DB-only, which is correct behavior for a cache."""
    try:
        await redis_client.set(key, value, ex=ttl)
    except redis.RedisError:
        logger.warning("Redis write failed for key=%s", key, exc_info=True)


async def cache_delete_pattern(pattern: str) -> None:
    """Delete all keys matching a glob pattern. Used after ingestion
    to invalidate stale cached responses."""
    try:
        async for key in redis_client.scan_iter(match=pattern):
            await redis_client.delete(key)
    except redis.RedisError:
        logger.warning("Redis pattern delete failed for pattern=%s", pattern, exc_info=True)
