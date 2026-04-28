import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
import fakeredis
import mongomock

@pytest.fixture
def mock_redis():
    """Mock Redis client for testing."""
    client = fakeredis.FakeRedis()
    mock_wrapper = AsyncMock()
    mock_wrapper.client = client
    # Add methods needed by the app
    mock_wrapper.get_payload.return_value = b'{"test": "data"}'
    mock_wrapper.ping.return_value = True
    return mock_wrapper

@pytest.fixture
def mock_mongo():
    """Mock MongoDB client for testing."""
    client = mongomock.MongoClient()
    mock_wrapper = AsyncMock()
    mock_wrapper.client = client
    mock_wrapper.get_payload.return_value = b'{"test": "data"}'
    mock_wrapper.ping.return_value = True
    return mock_wrapper

@pytest.fixture
def mock_s3():
    """Mock S3 client for testing."""
    mock_wrapper = AsyncMock()
    mock_wrapper.get_payload.return_value = b'{"test": "data"}'
    mock_wrapper.ping.return_value = True
    return mock_wrapper

@pytest.fixture
def mock_db_session():
    """Mock SQLAlchemy AsyncSession."""
    session = AsyncMock(spec=AsyncSession)
    return session
