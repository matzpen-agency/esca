import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
import uuid
import os
from fastapi import HTTPException

# Mocking the settings before importing auth
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["JWT_ALGORITHM"] = "HS256"

from broker_app.api.auth import create_access_token, get_current_user, require_admin, require_project_role
from esca_core.models import User, ProjectRole, ProjectMember

class TestAuth(unittest.IsolatedAsyncioTestCase):
    async def test_create_and_verify_token(self):
        user_id = str(uuid.uuid4())
        token = create_access_token(data={"sub": user_id})
        self.assertIsNotNone(token)
        
        db = AsyncMock()
        user = User(id=uuid.UUID(user_id), email="test@example.com", is_admin=False)
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = user
        db.execute.return_value = mock_result
        
        verified_user = await get_current_user(token=token, db=db)
        self.assertEqual(verified_user.id, uuid.UUID(user_id))
        self.assertEqual(verified_user.email, "test@example.com")

    async def test_require_admin_fail(self):
        user = User(id=uuid.uuid4(), email="user@example.com", is_admin=False)
        
        with self.assertRaises(HTTPException) as cm:
            await require_admin(user=user)
        self.assertEqual(cm.exception.status_code, 403)
        self.assertIn("Admin privileges required", cm.exception.detail)

    async def test_require_project_role_success(self):
        project_id = uuid.uuid4()
        user_id = uuid.uuid4()
        user = User(id=user_id, email="manager@example.com")
        
        db = AsyncMock()
        member = ProjectMember(project_id=project_id, user_id=user_id, role=ProjectRole.MANAGER)
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = member
        db.execute.return_value = mock_result
        
        dep = require_project_role(ProjectRole.DEVELOPER)
        result = await dep(project_id=project_id, user=user, db=db)
        self.assertEqual(result, member)

    async def test_require_project_role_insufficient(self):
        project_id = uuid.uuid4()
        user_id = uuid.uuid4()
        user = User(id=user_id, email="guest@example.com")
        
        db = AsyncMock()
        member = ProjectMember(project_id=project_id, user_id=user_id, role=ProjectRole.GUEST)
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = member
        db.execute.return_value = mock_result
        
        dep = require_project_role(ProjectRole.DEVELOPER)
        with self.assertRaises(HTTPException) as cm:
            await dep(project_id=project_id, user=user, db=db)
        self.assertEqual(cm.exception.status_code, 403)
        self.assertIn("Insufficient permissions", cm.exception.detail)

if __name__ == '__main__':
    unittest.main()
