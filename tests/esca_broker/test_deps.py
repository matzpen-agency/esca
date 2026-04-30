import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from broker_app.api.deps import get_db, get_redis, get_mongo, get_s3
from broker_app.api.auth import get_current_api_key, get_optional_api_key
from fastapi import HTTPException, Request
import uuid
from fastapi.security import HTTPAuthorizationCredentials

@pytest.mark.asyncio
async def test_get_db():
    with patch("broker_app.api.deps.AsyncSession") as mock_session:
        gen = get_db()
        await anext(gen)
        # Should yield a session
        mock_session.assert_called_once()

@pytest.mark.asyncio
async def test_get_storage_deps():
    mock_request = MagicMock(spec=Request)
    mock_request.app.state.redis = "redis"
    mock_request.app.state.mongo = "mongo"
    mock_request.app.state.s3 = "s3"
    
    assert get_redis(mock_request) == "redis"
    assert get_mongo(mock_request) == "mongo"
    assert get_s3(mock_request) == "s3"

@pytest.mark.asyncio
async def test_get_current_api_key_success():
    from esca_core.models import ApiKey
    mock_db = AsyncMock()
    mock_result = MagicMock()
    key_id = uuid.uuid4()
    mock_result.scalar_one_or_none.return_value = ApiKey(id=key_id, key_hash="hash", is_active=True, project_id=uuid.uuid4())
    mock_db.execute.return_value = mock_result
    
    auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials="test_key")
    
    res = await get_optional_api_key(auth, mock_db)
    assert res.id == key_id

@pytest.mark.asyncio
async def test_get_current_api_key_invalid():
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials="bad_key")
    
    res = await get_optional_api_key(auth, mock_db)
    assert res is None
    
    with pytest.raises(HTTPException) as exc:
        await get_current_api_key(None)
    assert exc.value.status_code == 401

@pytest.mark.asyncio
async def test_get_current_api_key_inactive():
    from esca_core.models import ApiKey
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials="test_key")
    
    res = await get_optional_api_key(auth, mock_db)
    assert res is None
    
    with pytest.raises(HTTPException) as exc:
        await get_current_api_key(None)
    assert exc.value.status_code == 401
