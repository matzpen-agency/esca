import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from broker_app.main import lifespan
from fastapi import FastAPI

@pytest.mark.asyncio
async def test_lifespan():
    app = FastAPI()
    
    # Each tier is created only when its URL is configured (651da90); configure all three.
    with patch.multiple("broker_app.main.settings", REDIS_URL="redis://test", MONGO_URL="mongodb://test", S3_ENDPOINT_URL="http://s3.test"), \
         patch("broker_app.main.RedisClient") as mock_redis_class, \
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
        
@pytest.mark.asyncio
async def test_auth_config():
    from broker_app.main import app
    from httpx import AsyncClient, ASGITransport
    
    # Mock settings
    with patch("broker_app.main.settings") as mock_settings:
        mock_settings.google_configured = True
        mock_settings.keycloak_configured = False
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/auth/config")
            assert response.status_code == 200
            data = response.json()
            assert len(data["methods"]) == 1
            assert data["methods"][0]["id"] == "google"
            
        mock_settings.google_configured = True
        mock_settings.keycloak_configured = True
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/auth/config")
            assert response.status_code == 200
            data = response.json()
            assert len(data["methods"]) == 2
