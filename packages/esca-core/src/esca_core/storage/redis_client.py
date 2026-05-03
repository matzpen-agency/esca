import redis.asyncio as redis
from typing import Optional

class RedisClient:
    def __init__(self, url: str, ssl_ca_certs: Optional[str] = None):
        self._url = url
        kwargs = {}
        if ssl_ca_certs:
            kwargs['ssl_ca_certs'] = ssl_ca_certs
            kwargs['ssl_cert_reqs'] = "required"
        self._pool = redis.ConnectionPool.from_url(url, max_connections=50, **kwargs)

    @property
    def client(self) -> redis.Redis:
        return redis.Redis.from_pool(self._pool)

    async def get_payload(self, key: str) -> Optional[bytes]:
        async with self.client as client:
            return await client.get(key)

    async def set_payload(self, key: str, payload: bytes, timeout: Optional[int] = None) -> None:
        async with self.client as client:
            await client.set(key, payload, ex=timeout)

    async def delete_payload(self, key: str) -> None:
        async with self.client as client:
            await client.delete(key)

    async def ping(self) -> bool:
        async with self.client as client:
            return await client.ping()

    async def close(self):
        await self._pool.disconnect()
