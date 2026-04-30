from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, delete
from broker_app.api.deps import get_db
from broker_app.api.auth import get_current_user, require_admin, require_project_role
from esca_core.models import User, ProjectMember, ProjectRole, UserRead, ProjectMemberRead
from typing import List
import uuid
from pydantic import BaseModel

router = APIRouter(tags=["Users"])

@router.get("/me", response_model=UserRead)
async def get_me(user: User = Depends(get_current_user)):
    return user

@router.get("/users", response_model=List[UserRead])
async def list_users(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    stmt = select(User)
    result = await db.execute(stmt)
    return result.scalars().all()

@router.get("/projects/{project_id}/members", response_model=List[ProjectMemberRead])
async def list_project_members(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    member: ProjectMember = Depends(require_project_role(ProjectRole.GUEST))
):
    stmt = select(User, ProjectMember).join(ProjectMember).where(ProjectMember.project_id == project_id)
    result = await db.execute(stmt)
    members = []
    for user, pm in result:
        members.append({
            "user_id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": pm.role,
            "added_at": pm.added_at
        })
    return members

@router.post("/projects/{project_id}/members")
async def add_project_member(
    project_id: uuid.UUID,
    email: str,
    role: ProjectRole = ProjectRole.DEVELOPER,
    db: AsyncSession = Depends(get_db),
    manager: ProjectMember = Depends(require_project_role(ProjectRole.DEVELOPER))
):
    # Only managers can promote someone to manager
    if role == ProjectRole.MANAGER and manager.role != ProjectRole.MANAGER:
        raise HTTPException(status_code=403, detail="Only managers can add other managers")

    # Find user by email
    stmt = select(User).where(User.email == email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check if already a member
    stmt = select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == user.id)
    result = await db.execute(stmt)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User is already a member")

    new_member = ProjectMember(project_id=project_id, user_id=user.id, role=role)
    db.add(new_member)
    await db.commit()
    return {"message": "Member added"}

@router.delete("/projects/{project_id}/members/{user_id}")
async def remove_project_member(
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    manager: ProjectMember = Depends(require_project_role(ProjectRole.DEVELOPER))
):
    # Check target member role
    stmt = select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id)
    result = await db.execute(stmt)
    target_member = result.scalar_one_or_none()
    if not target_member:
        raise HTTPException(status_code=404, detail="Member not found")

    # Only managers can remove other managers
    if target_member.role == ProjectRole.MANAGER and manager.role != ProjectRole.MANAGER:
        raise HTTPException(status_code=403, detail="Only managers can remove other managers")
    
    # Cannot remove yourself if you are the last manager? (Simplification: just delete)
    
    await db.delete(target_member)
    await db.commit()
    return {"message": "Member removed"}


class UserUpdate(BaseModel):
    is_admin: bool

@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    update: UserUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.is_admin = update.is_admin
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
