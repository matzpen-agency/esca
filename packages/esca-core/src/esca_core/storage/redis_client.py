import redis.asyncio as redis
from typing import Optional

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
        self._url = url
        self._key_prefix = key_prefix
        kwargs = {}
        
        if username:
            kwargs['username'] = username
        if password:
            kwargs['password'] = password
        if ssl is not None:
            kwargs['ssl'] = ssl
            
        if ssl_ca_certs:
            kwargs['ssl_ca_certs'] = ssl_ca_certs
            if ssl_cert_reqs is None:
                kwargs['ssl_cert_reqs'] = "required"
        
        if ssl_cert_reqs:
            kwargs['ssl_cert_reqs'] = ssl_cert_reqs
            
        self._pool = redis.ConnectionPool.from_url(url, max_connections=50, **kwargs)

    def _get_full_key(self, key: str) -> str:
        if self._key_prefix:
            return f"{self._key_prefix}:{key}"
        return key

    @property
    def client(self) -> redis.Redis:
        return redis.Redis.from_pool(self._pool)

    async def get_payload(self, key: str) -> Optional[bytes]:
        full_key = self._get_full_key(key)
        async with self.client as client:
            return await client.get(full_key)

    async def set_payload(self, key: str, payload: bytes, timeout: Optional[int] = None) -> None:
        full_key = self._get_full_key(key)
        async with self.client as client:
            await client.set(full_key, payload, ex=timeout)

    async def delete_payload(self, key: str) -> None:
        full_key = self._get_full_key(key)
        async with self.client as client:
            await client.delete(full_key)

    async def ping(self) -> bool:
        async with self.client as client:
            return await client.ping()

    async def close(self):
        await self._pool.disconnect()
