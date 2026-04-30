import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import hashlib
from unittest.mock import AsyncMock, MagicMock
import uuid

from broker_app.api.auth import get_current_api_key, get_optional_api_key
from esca_core.models import ApiKey

@pytest.mark.asyncio
async def test_get_current_api_key_valid(mock_db_session, mock_redis):
    # Setup mock DB response
    token = "test_token_123"
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    db_key = ApiKey(key_hash=token_hash, is_active=True, project_id=uuid.uuid4(), id=uuid.uuid4())
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = db_key
    mock_db_session.execute.return_value = mock_result
    
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    
    result = await get_optional_api_key(credentials=credentials, db=mock_db_session, redis=mock_redis)
    
    assert result == db_key
    assert result == db_key

@pytest.mark.asyncio
async def test_get_current_api_key_invalid(mock_db_session, mock_redis):
    token = "invalid_token"
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    
    res = await get_optional_api_key(credentials=credentials, db=mock_db_session, redis=mock_redis)
    assert res is None
    
    with pytest.raises(HTTPException) as exc:
        await get_current_api_key(api_key=None)
    assert exc.value.status_code == 401
