import asyncio
import sys
import os

# Add paths to sys.path
sys.path.insert(0, os.path.abspath("packages/esca-core/src"))

from esca_core.storage.redis_client import RedisClient
from unittest.mock import MagicMock, patch

async def run_verification():
    print("Verifying RedisClient configuration...")
    url = "redis://localhost:6379"
    
    with patch("redis.ConnectionPool.from_url") as mock_from_url:
        client = RedisClient(
            url=url,
            username="user",
            password="pass",
            ssl=True,
            ssl_cert_reqs="none",
            key_prefix="test"
        )
        
        mock_from_url.assert_called_once()
        _, kwargs = mock_from_url.call_args
        assert kwargs["username"] == "user"
        assert kwargs["password"] == "pass"
        assert kwargs["ssl"] is True
        assert kwargs["ssl_cert_reqs"] == "none"
        print("✓ Configuration verification passed")

    print("Verifying RedisClient key prefix logic...")
    with patch("redis.ConnectionPool.from_url"):
        with patch("redis.Redis.from_pool") as mock_from_pool:
            mock_redis = MagicMock()
            mock_from_pool.return_value = mock_redis
            
            # Mock async context manager
            mock_redis.__aenter__.return_value = mock_redis
            mock_redis.get.return_value = asyncio.Future()
            mock_redis.get.return_value.set_result(b"data")
            
            mock_redis.set.return_value = asyncio.Future()
            mock_redis.set.return_value.set_result(True)
            
            mock_redis.delete.return_value = asyncio.Future()
            mock_redis.delete.return_value.set_result(1)
            
            client = RedisClient(url=url, key_prefix="myapp")
            
            await client.get_payload("mykey")
            mock_redis.get.assert_called_with("myapp:mykey")
            
            await client.set_payload("mykey", b"value")
            mock_redis.set.assert_called_with("myapp:mykey", b"value", ex=None)
            
            await client.delete_payload("mykey")
            mock_redis.delete.assert_called_with("myapp:mykey")
            print("✓ Key prefix verification passed")

if __name__ == "__main__":
    asyncio.run(run_verification())
