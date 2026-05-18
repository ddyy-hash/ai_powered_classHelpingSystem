"""Redis connection management."""

from typing import Optional

try:
    import redis.asyncio as redis
except ModuleNotFoundError:  # pragma: no cover - optional dependency in lightweight test envs
    redis = None

from common.core.config import settings


class RedisClient:
    """Redis async client wrapper."""

    def __init__(self):
        self._pool = None
        self._client = None

    async def connect(self):
        """Connect to Redis."""
        if redis is None:
            raise RuntimeError("redis package is not installed")
        if self._client is None:
            self._pool = redis.ConnectionPool.from_url(
                settings.get_redis_url(),
                max_connections=20,
                decode_responses=True,
            )
            self._client = redis.Redis(connection_pool=self._pool)
        return self._client

    async def disconnect(self):
        """Disconnect from Redis."""
        if self._client:
            await self._client.close()
        if self._pool:
            await self._pool.disconnect()
        self._client = None
        self._pool = None

    @property
    def client(self):
        """Get Redis client."""
        if self._client is None:
            raise RuntimeError("Redis not connected. Call connect() first.")
        return self._client


redis_client = RedisClient()


async def get_redis():
    """Get Redis client."""
    return await redis_client.connect()
