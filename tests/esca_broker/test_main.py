import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from broker_app.main import lifespan
from fastapi import FastAPI

@pytest.mark.asyncio
async def test_lifespan():
    app = FastAPI()
    
    with patch("broker_app.main.RedisClient") as mock_redis_class, \
         patch("broker_app.main.MongoClient") as mock_mongo_class, \
         patch("broker_app.main.S3Client") as mock_s3_class, \
         patch("broker_app.main.asyncio.sleep", side_effect=[None, Exception("Stop loop")]) as mock_sleep, \
         patch("broker_app.main.run_data_purge", return_value=1) as mock_purge:
        
        mock_redis = MagicMock()
        mock_redis.close = AsyncMock()
        mock_redis_class.return_value = mock_redis
        
        mock_mongo = MagicMock()
        mock_mongo_class.return_value = mock_mongo
        
        mock_s3 = MagicMock()
        mock_s3.ensure_bucket = AsyncMock()
        mock_s3_class.return_value = mock_s3
        
        # Test the lifespan context manager
        async with lifespan(app):
            assert hasattr(app.state, "redis")
            assert hasattr(app.state, "mongo")
            assert hasattr(app.state, "s3")
            mock_s3.ensure_bucket.assert_called_once()
            
            # Allow the background task to run a bit
            import asyncio
            await asyncio.sleep(0.1)
            
        mock_redis.close.assert_called_once()
        mock_mongo.close.assert_called_once()
