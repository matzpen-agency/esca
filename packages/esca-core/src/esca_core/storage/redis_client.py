import redis.asyncio as redis
from typing import Optional
import asyncio

class RedisClient:
    def __init__(
        self, 
        url: str, 
        ssl_ca_certs: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        ssl: Optional[bool] = None,
        ssl_cert_reqs: Optional[str] = None,
        key_prefix: Optional[str] = None
    ):
        if ssl is True and url.startswith("redis://"):
            url = url.replace("redis://", "rediss://", 1)

        self._url = url
        self._key_prefix = key_prefix
        kwargs = {}
        
        if username:
            kwargs['username'] = username
        if password:
            kwargs['password'] = password

        # SSL arguments are only valid for SSLConnection (rediss:// scheme)
        if url.startswith("rediss://"):
            if ssl_ca_certs:
                kwargs['ssl_ca_certs'] = ssl_ca_certs
            if ssl_cert_reqs:
                kwargs['ssl_cert_reqs'] = ssl_cert_reqs
            elif ssl_ca_certs:
                kwargs['ssl_cert_reqs'] = "required"
        
        self._pool = redis.ConnectionPool.from_url(url, max_connections=50, **kwargs)
        # One client for every request, borrowing the shared pool. (Redis.from_pool would make
        # each client own the pool, and closing it after a request disconnected the pool under
        # every other request in flight: concurrent saves failed with "Connection closed".)
        self._redis = redis.Redis(connection_pool=self._pool)

    def _get_full_key(self, key: str) -> str:
        if self._key_prefix:
            return f"{self._key_prefix}:{key}"
        return key

    @property
    def client(self) -> redis.Redis:
        return self._redis

    async def get_payload(self, key: str) -> Optional[bytes]:
        return await self._redis.get(self._get_full_key(key))

    async def set_payload(self, key: str, payload: bytes, timeout: Optional[int] = None) -> None:
        await self._redis.set(self._get_full_key(key), payload, ex=timeout)

    async def exists(self, key: str) -> bool:
        return bool(await self._redis.exists(self._get_full_key(key)))

    async def delete_payload(self, key: str) -> None:
        await self._redis.delete(self._get_full_key(key))

    async def ping(self) -> bool:
        return await asyncio.wait_for(self._redis.ping(), timeout=2.0)

    async def close(self):
        await self._redis.aclose()
        await self._pool.disconnect()
