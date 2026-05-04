import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from esca_core.storage.redis_client import RedisClient

@pytest.mark.asyncio
async def test_redis_client_init_config():
    url = "redis://localhost:6379"
    # Patch where it's used in the module
    with patch("esca_core.storage.redis_client.redis.ConnectionPool.from_url") as mock_from_url:
        RedisClient(
            url=url,
            username="user",
            password="pass",
            ssl=True,
            ssl_cert_reqs="none",
            key_prefix="test"
        )
        
        mock_from_url.assert_called_once()
        args, kwargs = mock_from_url.call_args
        assert args[0] == url
        assert kwargs["username"] == "user"
        assert kwargs["password"] == "pass"
        assert kwargs["ssl"] is True
        assert kwargs["ssl_cert_reqs"] == "none"

@pytest.mark.asyncio
async def test_redis_client_key_prefix():
    url = "redis://localhost:6379"
    with patch("esca_core.storage.redis_client.redis.ConnectionPool.from_url"):
        with patch("esca_core.storage.redis_client.redis.Redis.from_pool") as mock_from_pool:
            mock_redis = MagicMock()
            mock_from_pool.return_value = mock_redis
            
            # Mock async context manager
            # When using 'async with self.client as client', 
            # client is the return value of __aenter__
            mock_redis.__aenter__ = AsyncMock(return_value=mock_redis)
            mock_redis.__aexit__ = AsyncMock(return_value=None)
            
            # These are awaited, so they should return awaitables (or be AsyncMocks)
            mock_redis.get = AsyncMock(return_value=b"data")
            mock_redis.set = AsyncMock(return_value=True)
            mock_redis.delete = AsyncMock(return_value=1)
            
            client = RedisClient(url=url, key_prefix="myapp")
            
            # Test get
            await client.get_payload("mykey")
            mock_redis.get.assert_called_once_with("myapp:mykey")
            
            # Test set
            await client.set_payload("mykey", b"value")
            mock_redis.set.assert_called_once_with("myapp:mykey", b"value", ex=None)
            
            # Test delete
            await client.delete_payload("mykey")
            mock_redis.delete.assert_called_once_with("myapp:mykey")

@pytest.mark.asyncio
async def test_redis_client_ssl_ca_certs_default():
    url = "redis://localhost:6379"
    with patch("esca_core.storage.redis_client.redis.ConnectionPool.from_url") as mock_from_url:
        RedisClient(
            url=url,
            ssl_ca_certs="/path/to/ca.crt"
        )
        
        assert mock_from_url.call_args is not None
        _, kwargs = mock_from_url.call_args
        assert kwargs["ssl_ca_certs"] == "/path/to/ca.crt"
        assert kwargs["ssl_cert_reqs"] == "required"
