import pytest
from fastapi import HTTPException
from unittest.mock import AsyncMock, MagicMock
import uuid
from esca_core.models import User, ProjectMember, ProjectRole
from broker_app.api.users import (
    get_me, 
    list_users, 
    list_project_members, 
    add_project_member, 
    remove_project_member, 
    update_user,
    UserUpdate
)

@pytest.mark.asyncio
async def test_get_me():
    user = User(id=uuid.uuid4(), email="me@example.com")
    assert await get_me(user=user) == user

@pytest.mark.asyncio
async def test_list_users(mock_db_session):
    admin = User(id=uuid.uuid4(), is_admin=True)
    users = [User(id=uuid.uuid4()), User(id=uuid.uuid4())]
    
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = users
    mock_db_session.execute.return_value = mock_result
    
    result = await list_users(db=mock_db_session, admin=admin)
    assert result == users

@pytest.mark.asyncio
async def test_list_project_members(mock_db_session):
    project_id = uuid.uuid4()
    user = User(id=uuid.uuid4(), email="member@example.com", full_name="Member")
    pm = ProjectMember(project_id=project_id, user_id=user.id, role=ProjectRole.DEVELOPER)
    
    mock_result = MagicMock()
    mock_result.__iter__.return_value = [(user, pm)]
    mock_db_session.execute.return_value = mock_result
    
    result = await list_project_members(project_id=project_id, db=mock_db_session, member=pm)
    assert len(result) == 1
    assert result[0]["email"] == "member@example.com"
    assert result[0]["role"] == ProjectRole.DEVELOPER

@pytest.mark.asyncio
async def test_add_project_member(mock_db_session):
    project_id = uuid.uuid4()
    manager_id = uuid.uuid4()
    manager_pm = ProjectMember(project_id=project_id, user_id=manager_id, role=ProjectRole.MANAGER)
    
    new_user = User(id=uuid.uuid4(), email="new@example.com")
    
    # 1. Find user by email
    mock_result_user = MagicMock()
    mock_result_user.scalar_one_or_none.return_value = new_user
    
    # 2. Check if already a member
    mock_result_member = MagicMock()
    mock_result_member.scalar_one_or_none.return_value = None
    
    mock_db_session.execute.side_effect = [mock_result_user, mock_result_member]
    
    result = await add_project_member(
        project_id=project_id, 
        email="new@example.com", 
        role=ProjectRole.DEVELOPER, 
        db=mock_db_session, 
        manager=manager_pm
    )
    assert result == {"message": "Member added"}
    assert mock_db_session.add.called

@pytest.mark.asyncio
async def test_add_project_member_errors(mock_db_session):
    project_id = uuid.uuid4()
    dev_pm = ProjectMember(project_id=project_id, user_id=uuid.uuid4(), role=ProjectRole.DEVELOPER)
    
    # Error: Developer trying to add Manager
    with pytest.raises(HTTPException) as exc:
        await add_project_member(
            project_id=project_id, 
            email="any@example.com", 
            role=ProjectRole.MANAGER, 
            db=mock_db_session, 
            manager=dev_pm
        )
    assert exc.value.status_code == 403
    
    # Error: User not found
    mock_result_none = MagicMock()
    mock_result_none.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result_none
    
    with pytest.raises(HTTPException) as exc:
        await add_project_member(
            project_id=project_id, 
            email="missing@example.com", 
            db=mock_db_session, 
            manager=dev_pm
        )
    assert exc.value.status_code == 404
    
    # Error: Already a member
    user = User(id=uuid.uuid4(), email="exists@example.com")
    mock_result_user = MagicMock()
    mock_result_user.scalar_one_or_none.return_value = user
    mock_result_member = MagicMock()
    mock_result_member.scalar_one_or_none.return_value = ProjectMember()
    mock_db_session.execute.side_effect = [mock_result_user, mock_result_member]
    
    with pytest.raises(HTTPException) as exc:
        await add_project_member(
            project_id=project_id, 
            email="exists@example.com", 
            db=mock_db_session, 
            manager=dev_pm
        )
    assert exc.value.status_code == 400

@pytest.mark.asyncio
async def test_remove_project_member(mock_db_session):
    project_id = uuid.uuid4()
    manager_pm = ProjectMember(project_id=project_id, user_id=uuid.uuid4(), role=ProjectRole.MANAGER)
    target_user_id = uuid.uuid4()
    target_pm = ProjectMember(project_id=project_id, user_id=target_user_id, role=ProjectRole.DEVELOPER)
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = target_pm
    mock_db_session.execute.return_value = mock_result
    
    result = await remove_project_member(
        project_id=project_id, 
        user_id=target_user_id, 
        db=mock_db_session, 
        manager=manager_pm
    )
    assert result == {"message": "Member removed"}
    assert mock_db_session.delete.called

@pytest.mark.asyncio
async def test_remove_project_member_errors(mock_db_session):
    project_id = uuid.uuid4()
    dev_pm = ProjectMember(project_id=project_id, user_id=uuid.uuid4(), role=ProjectRole.DEVELOPER)
    target_user_id = uuid.uuid4()
    
    # Error: Member not found
    mock_result_none = MagicMock()
    mock_result_none.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result_none
    
    with pytest.raises(HTTPException) as exc:
        await remove_project_member(project_id=project_id, user_id=target_user_id, db=mock_db_session, manager=dev_pm)
    assert exc.value.status_code == 404
    
    # Error: Developer trying to remove Manager
    target_pm = ProjectMember(project_id=project_id, user_id=target_user_id, role=ProjectRole.MANAGER)
    mock_result_target = MagicMock()
    mock_result_target.scalar_one_or_none.return_value = target_pm
    mock_db_session.execute.return_value = mock_result_target
    
    with pytest.raises(HTTPException) as exc:
        await remove_project_member(project_id=project_id, user_id=target_user_id, db=mock_db_session, manager=dev_pm)
    assert exc.value.status_code == 403

@pytest.mark.asyncio
async def test_update_user(mock_db_session):
    admin = User(id=uuid.uuid4(), is_admin=True)
    target_user_id = uuid.uuid4()
    target_user = User(id=target_user_id, is_admin=False)
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = target_user
    mock_db_session.execute.return_value = mock_result
    
    update = UserUpdate(is_admin=True)
    result = await update_user(user_id=target_user_id, update=update, db=mock_db_session, admin=admin)
    
    assert result.is_admin is True
    assert mock_db_session.commit.called

@pytest.mark.asyncio
async def test_update_user_errors(mock_db_session):
    admin = User(id=uuid.uuid4(), is_admin=True)
    
    mock_result_none = MagicMock()
    mock_result_none.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result_none
    
    with pytest.raises(HTTPException) as exc:
        await update_user(user_id=uuid.uuid4(), update=UserUpdate(is_admin=True), db=mock_db_session, admin=admin)
    assert exc.value.status_code == 404
