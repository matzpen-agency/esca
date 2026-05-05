import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
import hashlib
from unittest.mock import AsyncMock, MagicMock, patch
import uuid
import datetime
from datetime import timedelta

from broker_app.api.auth import (
    get_current_api_key, 
    get_optional_api_key, 
    create_access_token, 
    get_current_user, 
    require_admin, 
    require_project_role
)
from esca_core.models import ApiKey, User, ProjectMember, ProjectRole
from broker_app.config import settings

@pytest.mark.asyncio
async def test_create_access_token():
    # Test default expiration
    token = create_access_token(data={"sub": "user123"})
    assert token is not None
    
    # Test custom expiration
    expires = timedelta(minutes=30)
    token_custom = create_access_token(data={"sub": "user123"}, expires_delta=expires)
    assert token_custom is not None

@pytest.mark.asyncio
async def test_get_current_user_valid(mock_db_session):
    user_id = uuid.uuid4()
    token = create_access_token(data={"sub": str(user_id)})
    
    user = User(id=user_id, email="test@example.com", is_admin=False)
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = user
    mock_db_session.execute.return_value = mock_result
    
    # Test via query param
    result = await get_current_user(token=None, token_query=token, db=mock_db_session)
    assert result == user
    
    # Test via header (oauth2_scheme)
    result = await get_current_user(token=token, db=mock_db_session)
    assert result == user

@pytest.mark.asyncio
async def test_get_current_user_errors(mock_db_session):
    # No token
    with pytest.raises(HTTPException) as exc:
        await get_current_user(token=None, token_query=None, db=mock_db_session)
    assert exc.value.status_code == 401
    
    # Invalid token
    with pytest.raises(HTTPException) as exc:
        await get_current_user(token="invalid", db=mock_db_session)
    assert exc.value.status_code == 401
    
    # User not found
    token = create_access_token(data={"sub": str(uuid.uuid4())})
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc:
        await get_current_user(token=token, db=mock_db_session)
    assert exc.value.status_code == 401

@pytest.mark.asyncio
async def test_get_current_user_no_sub(mock_db_session):
    from jose import jwt
    # Valid token but missing 'sub'
    token = jwt.encode({"email": "test@test.com"}, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    
    with pytest.raises(HTTPException) as exc:
        await get_current_user(token=token, db=mock_db_session)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token"

@pytest.mark.asyncio
async def test_require_admin():
    user_admin = User(id=uuid.uuid4(), is_admin=True)
    user_regular = User(id=uuid.uuid4(), is_admin=False)
    
    assert await require_admin(user_admin) == user_admin
    
    with pytest.raises(HTTPException) as exc:
        await require_admin(user_regular)
    assert exc.value.status_code == 403

@pytest.mark.asyncio
async def test_require_project_role(mock_db_session):
    project_id = uuid.uuid4()
    user_id = uuid.uuid4()
    user = User(id=user_id, is_admin=False)
    
    # Success case: MANAGER
    member = ProjectMember(project_id=project_id, user_id=user_id, role=ProjectRole.MANAGER)
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = member
    mock_db_session.execute.return_value = mock_result
    
    dep = require_project_role(ProjectRole.DEVELOPER)
    result = await dep(project_id=project_id, user=user, db=mock_db_session)
    assert result == member
    
    # Fail case: GUEST trying to be DEVELOPER
    member.role = ProjectRole.GUEST
    with pytest.raises(HTTPException) as exc:
        await dep(project_id=project_id, user=user, db=mock_db_session)
    assert exc.value.status_code == 403
    
    # Fail case: Not a member
    mock_result.scalar_one_or_none.return_value = None
    with pytest.raises(HTTPException) as exc:
        await dep(project_id=project_id, user=user, db=mock_db_session)
    assert exc.value.status_code == 403

    # Admin bypass
    admin = User(id=uuid.uuid4(), is_admin=True)
    result = await dep(project_id=project_id, user=admin, db=mock_db_session)
    assert result.user_id == admin.id
    assert result.role == ProjectRole.MANAGER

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
    
    # Test get_current_api_key success
    assert await get_current_api_key(api_key=db_key) == db_key

@pytest.mark.asyncio
async def test_get_current_api_key_invalid(mock_db_session, mock_redis):
    token = "invalid_token"
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    
    res = await get_optional_api_key(credentials=credentials, db=mock_db_session, redis=mock_redis)
    assert res is None
    
    # Test with no credentials
    res = await get_optional_api_key(credentials=None, db=mock_db_session, redis=mock_redis)
    assert res is None

    # Test with empty credentials
    credentials_empty = HTTPAuthorizationCredentials(scheme="Bearer", credentials="")
    res = await get_optional_api_key(credentials=credentials_empty, db=mock_db_session, redis=mock_redis)
    assert res is None

    with pytest.raises(HTTPException) as exc:
        await get_current_api_key(api_key=None)
    assert exc.value.status_code == 401
