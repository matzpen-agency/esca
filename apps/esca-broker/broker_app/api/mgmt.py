from fastapi import APIRouter, Depends, HTTPException, status, Response, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from broker_app.api.deps import get_db, get_redis, get_mongo, get_s3
from esca_core.models import Project, ApiKey, EscaPointer, ProjectMember, ProjectRole, ScopedToken, User
from broker_app.api.logic import get_payload_from_tier
from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated
from sqlalchemy import func
import uuid
import secrets
import hashlib
from sqlalchemy import delete
from datetime import datetime, timedelta, timezone
from broker_app.config import settings
from broker_app.api.auth import get_current_user, require_admin, require_project_role
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Management"])

# --- Schemas ---

class ProjectCreate(BaseModel):
    name: str
    quota_bytes: Annotated[int, Field(gt=0)] = 1073741824  # 1GB default
    retention_hours: int | None = None

class ProjectUpdate(BaseModel):
    name: str | None = None
    quota_bytes: Annotated[int | None, Field(gt=0)] = None
    retention_hours: int | None = None

class ProjectWithRole(Project):
    role: ProjectRole
    used_bytes: int = 0
    
    # Explicitly mark these as required for the API response
    id: uuid.UUID
    name: str
    quota_bytes: int
    created_at: datetime


class ApiKeyCreate(BaseModel):
    project_id: uuid.UUID
    label: str = "Default Key"

class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    label: str
    is_active: bool
    created_at: str
    last_used: str | None = None

class ProjectStats(BaseModel):
    id: uuid.UUID
    name: str
    storage_bytes: int

class StatsResponse(BaseModel):
    total_projects: int
    total_keys: int
    tier_distribution: dict[str, int]
    total_storage_bytes: int
    projects_by_usage: list[ProjectStats]

class HealthResponse(BaseModel):
    postgres: str
    redis: str
    mongo: str
    s3: str
    status: str
    postgres_error: str | None = None
    redis_error: str | None = None
    mongo_error: str | None = None
    s3_error: str | None = None

class CleanupResponse(BaseModel):
    status: str
    cleaned_count: int

# --- Project Routes ---

@router.get("/projects", response_model=list[ProjectWithRole])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if user.is_admin:
        # Admins see all projects and have MANAGER role for all
        stmt = select(Project, func.sum(EscaPointer.size_bytes).label("used_bytes")) \
            .join(EscaPointer, Project.id == EscaPointer.project_id, isouter=True) \
            .group_by(Project.id) \
            .order_by(Project.name)
        result = await db.execute(stmt)
        return [ProjectWithRole(**p.model_dump(), role=ProjectRole.MANAGER, used_bytes=int(used or 0)) for p, used in result.all()]
    else:
        # Regular users see projects they are members of
        stmt = select(Project, func.sum(EscaPointer.size_bytes).label("used_bytes"), ProjectMember.role) \
            .join(ProjectMember) \
            .join(EscaPointer, Project.id == EscaPointer.project_id, isouter=True) \
            .where(ProjectMember.user_id == user.id) \
            .group_by(Project.id, ProjectMember.role) \
            .order_by(Project.name)
        result = await db.execute(stmt)
        return [ProjectWithRole(**p.model_dump(), role=role, used_bytes=int(used or 0)) for p, used, role in result.all()]

@router.post("/projects")
async def create_project(
    project_in: ProjectCreate, 
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # Validation
    if project_in.retention_hours is not None:
        if project_in.retention_hours < settings.MIN_RETENTION_HOURS or project_in.retention_hours > settings.MAX_RETENTION_HOURS:
            raise HTTPException(
                status_code=400, 
                detail=f"Retention must be between {settings.MIN_RETENTION_HOURS} and {settings.MAX_RETENTION_HOURS} hours"
            )
            
    project = Project(
        name=project_in.name, 
        quota_bytes=project_in.quota_bytes,
        retention_hours=project_in.retention_hours
    )
    db.add(project)
    try:
        await db.flush()
        # Add creator as manager
        pm = ProjectMember(project_id=project.id, user_id=user.id, role=ProjectRole.MANAGER)
        db.add(pm)
        await db.commit()
        await db.refresh(project)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    return project


@router.patch("/projects/{project_id}")
async def update_project(
    project_id: uuid.UUID, 
    project_in: ProjectUpdate, 
    db: AsyncSession = Depends(get_db),
    member: ProjectMember = Depends(require_project_role(ProjectRole.DEVELOPER))
):
    stmt = select(Project).where(Project.id == project_id)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project_in.retention_hours is not None:
        if project_in.retention_hours < settings.MIN_RETENTION_HOURS or project_in.retention_hours > settings.MAX_RETENTION_HOURS:
            raise HTTPException(
                status_code=400, 
                detail=f"Retention must be between {settings.MIN_RETENTION_HOURS} and {settings.MAX_RETENTION_HOURS} hours"
            )
        project.retention_hours = project_in.retention_hours
    
    if project_in.name is not None:
        project.name = project_in.name
    
    if project_in.quota_bytes is not None:
        project.quota_bytes = project_in.quota_bytes
        
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: uuid.UUID, 
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3),
    member: ProjectMember = Depends(require_project_role(ProjectRole.MANAGER))
):
    stmt = select(Project).where(Project.id == project_id)
    result = await db.execute(stmt)
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # 1. Fetch and delete all associated pointers and their physical storage
    pointer_stmt = select(EscaPointer).where(EscaPointer.project_id == project_id)
    pointer_result = await db.execute(pointer_stmt)
    pointers = pointer_result.scalars().all()
    
    for pointer in pointers:
        try:
            if pointer.tier == "redis" and redis:
                await redis.delete_payload(pointer.physical_location)
            elif pointer.tier == "mongo" and mongo:
                await mongo.delete_payload(pointer.physical_location)
            elif pointer.tier == "s3" and s3:
                await s3.delete_payload(pointer.physical_location)
        except Exception as e:
            print(f"Warning: Failed to delete physical payload {pointer.physical_location} from {pointer.tier}: {e}")
    
    # 2. Bulk delete metadata
    await db.execute(delete(EscaPointer).where(EscaPointer.project_id == project_id))
    await db.execute(delete(ApiKey).where(ApiKey.project_id == project_id))
    await db.execute(delete(ProjectMember).where(ProjectMember.project_id == project_id))
    await db.execute(delete(Project).where(Project.id == project_id))
    
    await db.commit()
    
    return {"status": "success"}


# --- API Key Routes ---

@router.get("/keys", response_model=list[ApiKey])
async def list_keys(
    project_id: uuid.UUID | None = Query(None), 
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if project_id:
        await require_project_role(ProjectRole.GUEST)(project_id, user, db)
        stmt = select(ApiKey).where(ApiKey.project_id == project_id)
    else:
        # Return keys for all projects the user is a member of
        if user.is_admin:
            stmt = select(ApiKey)
        else:
            stmt = select(ApiKey).join(ProjectMember, ApiKey.project_id == ProjectMember.project_id).where(ProjectMember.user_id == user.id)
            
    result = await db.execute(stmt)
    return result.scalars().all()

@router.post("/keys")
async def create_key(
    key_in: ApiKeyCreate, 
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # Manually check project role since project_id is in the body
    member = await require_project_role(ProjectRole.DEVELOPER)(key_in.project_id, user, db)
    
    # Generate a raw key
    raw_key = f"esca_{secrets.token_urlsafe(32)}"
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
    
    api_key = ApiKey(
        project_id=key_in.project_id,
        user_id=member.user_id,
        key_hash=key_hash,
        label=key_in.label
    )
    db.add(api_key)
    try:
        await db.commit()
        await db.refresh(api_key)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    
    return {
        "id": api_key.id,
        "project_id": api_key.project_id,
        "label": api_key.label,
        "raw_key": raw_key,
        "created_at": api_key.created_at
    }

@router.delete("/keys/{key_id}")
async def delete_key(
    key_id: uuid.UUID, 
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    stmt = select(ApiKey).where(ApiKey.id == key_id)
    result = await db.execute(stmt)
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    # Check permissions for the project the key belongs to
    await require_project_role(ProjectRole.DEVELOPER)(api_key.project_id, user, db)
    
    await db.delete(api_key)
    await db.commit()
    return {"status": "success"}

# --- Stats Route ---

@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # Project count
    project_stmt = select(func.count(Project.id))
    project_result = await db.execute(project_stmt)
    total_projects = project_result.scalar() or 0
    
    # Key count
    key_stmt = select(func.count(ApiKey.id)).where(ApiKey.is_active == True)
    key_result = await db.execute(key_stmt)
    total_keys = key_result.scalar() or 0
    
    # Storage distribution
    pointer_stmt = select(EscaPointer.tier, func.sum(EscaPointer.size_bytes)).group_by(EscaPointer.tier)
    pointer_result = await db.execute(pointer_stmt)
    
    tier_distribution = {"redis": 0, "mongo": 0, "s3": 0}
    total_storage_bytes = 0
    
    for tier, size in pointer_result.all():
        tier_distribution[tier] = int(size or 0)
        total_storage_bytes += int(size or 0)
    
    # Storage by project
    project_usage_stmt = select(
        Project.id, 
        Project.name, 
        func.sum(EscaPointer.size_bytes).label("usage")
    ).join(EscaPointer, isouter=True).group_by(Project.id, Project.name).order_by(func.sum(EscaPointer.size_bytes).desc())
    
    project_usage_result = await db.execute(project_usage_stmt)
    projects_by_usage = [
        ProjectStats(id=row[0], name=row[1], storage_bytes=int(row[2] or 0))
        for row in project_usage_result.all()
    ]
        
    return {
        "total_projects": total_projects,
        "total_keys": total_keys,
        "tier_distribution": tier_distribution,
        "total_storage_bytes": total_storage_bytes,
        "projects_by_usage": projects_by_usage
    }

@router.get("/health", response_model=HealthResponse)
async def get_health(
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3),
    admin: User = Depends(require_admin)
):
    health = {
        "postgres": "down",
        "redis": "down",
        "mongo": "down",
        "s3": "down",
        "status": "unhealthy",
        "postgres_error": None,
        "redis_error": None,
        "mongo_error": None,
        "s3_error": None
    }
    
    # Check Postgres
    try:
        await db.execute(select(1))
        health["postgres"] = "up"
    except Exception as e:
        health["postgres_error"] = str(e)
    logger.info(f"Health Check: Postgres is {health['postgres']}" + (f" ({health['postgres_error']})" if health['postgres_error'] else ""))
    
    # Check Redis
    try:
        if redis:
            if await redis.ping():
                health["redis"] = "up"
            else:
                health["redis"] = "down"
        else:
            health["redis"] = "disabled"
    except Exception as e:
        health["redis"] = "down"
        health["redis_error"] = str(e)
    logger.info(f"Health Check: Redis is {health['redis']}" + (f" ({health['redis_error']})" if health['redis_error'] else ""))
    
    # Check Mongo
    try:
        if mongo:
            if await mongo.ping():
                health["mongo"] = "up"
        else:
            health["mongo"] = "disabled"
    except Exception as e:
        health["mongo"] = "down"
        health["mongo_error"] = str(e)
    logger.info(f"Health Check: MongoDB is {health['mongo']}" + (f" ({health['mongo_error']})" if health['mongo_error'] else ""))
    
    # Check S3
    try:
        if s3:
            if await s3.ping():
                health["s3"] = "up"
        else:
            health["s3"] = "disabled"
    except Exception as e:
        health["s3"] = "down"
        health["s3_error"] = str(e)
    logger.info(f"Health Check: S3 is {health['s3']}" + (f" ({health['s3_error']})" if health['s3_error'] else ""))

    # Only check statuses for enabled components
    active_statuses = [v for k, v in health.items() if k in ["postgres", "redis", "mongo", "s3"] and v != "disabled"]
    if all(v == "up" for v in active_statuses):
        health["status"] = "healthy"
    elif any(v == "up" for v in active_statuses):
        health["status"] = "degraded"
        
    return health

# --- Pointer Routes ---

@router.get("/pointers", response_model=list[EscaPointer])
async def list_pointers(
    project_id: list[uuid.UUID] = Query(None), 
    limit: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if not project_id:
        # If no project_id provided, return pointers from all projects the user is a member of
        if user.is_admin:
            stmt = select(EscaPointer)
        else:
            stmt = select(EscaPointer).join(ProjectMember, EscaPointer.project_id == ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    else:
        # Validate access to each project_id
        for pid in project_id:
            await require_project_role(ProjectRole.GUEST)(pid, user, db)
        stmt = select(EscaPointer).where(EscaPointer.project_id.in_(project_id))
    
    stmt = stmt.order_by(EscaPointer.created_at.desc())
    if limit:
        stmt = stmt.limit(limit)
        
    result = await db.execute(stmt)
    return result.scalars().all()

@router.get("/pointers/{esca_id}/download")
async def download_pointer(
    esca_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3),
    user: User = Depends(get_current_user)
):
    stmt = select(EscaPointer).where(EscaPointer.esca_id == esca_id)
    result = await db.execute(stmt)
    pointer = result.scalar_one_or_none()
    
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")

    await require_project_role(ProjectRole.GUEST)(pointer.project_id, user, db)

    data = await get_payload_from_tier(pointer, redis, mongo, s3)
    if data is None:
        raise HTTPException(status_code=404, detail="Physical payload not found in storage tier")

    # Guess extension
    ext = ".bin"
    if pointer.tier in ["redis", "mongo"]:
        ext = ".json"
    elif pointer.tier == "s3":
        if data.startswith(b"PAR1"):
            ext = ".parquet"
        elif data.startswith(b"{") or data.startswith(b"["):
            ext = ".json"
        elif b"," in data[:100] and b"\n" in data[:1000]:
            ext = ".csv"

    return Response(
        content=data, 
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=esca_{esca_id}{ext}"}
    )

@router.delete("/pointers/{esca_id}")
async def delete_pointer(
    esca_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3),
    user: User = Depends(get_current_user)
):
    stmt = select(EscaPointer).where(EscaPointer.esca_id == esca_id)
    result = await db.execute(stmt)
    pointer = result.scalar_one_or_none()
    
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")
    
    await require_project_role(ProjectRole.DEVELOPER)(pointer.project_id, user, db)
    
    try:
        if pointer.tier == "redis" and redis: await redis.delete_payload(pointer.physical_location)
        elif pointer.tier == "mongo" and mongo: await mongo.delete_payload(pointer.physical_location)
        elif pointer.tier == "s3" and s3: await s3.delete_payload(pointer.physical_location)
    except Exception as e:
        print(f"Cleanup warning: {e}")

    await db.delete(pointer)
    await db.commit()
    return {"status": "success"}

async def run_data_purge(db, redis, mongo, s3):
    """Internal helper to run the cleanup logic."""
    # 1. Fetch all projects with a retention policy
    stmt = select(Project).where(Project.retention_hours != None)
    result = await db.execute(stmt)
    projects = result.scalars().all()
    
    total_cleaned = 0
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    expired_pointers = {}

    for project in projects:
        cutoff = now - timedelta(hours=project.retention_hours)

        # Find expired pointers for this project
        pointer_stmt = select(EscaPointer).where(
            EscaPointer.project_id == project.id,
            EscaPointer.created_at < cutoff
        )
        pointer_result = await db.execute(pointer_stmt)
        for pointer in pointer_result.scalars().all():
            expired_pointers[pointer.esca_id] = pointer

    # Pointers saved with a TTL, in any project.
    ttl_result = await db.execute(select(EscaPointer).where(EscaPointer.expires_at < now))
    for pointer in ttl_result.scalars().all():
        expired_pointers[pointer.esca_id] = pointer

    for pointer in expired_pointers.values():
        try:
            if pointer.tier == "redis" and redis:
                await redis.delete_payload(pointer.physical_location)
            elif pointer.tier == "mongo" and mongo:
                await mongo.delete_payload(pointer.physical_location)
            elif pointer.tier == "s3" and s3:
                await s3.delete_payload(pointer.physical_location)
        except Exception as e:
            print(f"Batch cleanup warning: Failed to delete physical payload {pointer.physical_location}: {e}")
        
        await db.delete(pointer)
        total_cleaned += 1

    # Scoped tokens that can no longer authenticate (kept a day for audit).
    token_cutoff = now - timedelta(days=1)
    await db.execute(delete(ScopedToken).where(
        (ScopedToken.expires_at < token_cutoff) | (ScopedToken.revoked_at < token_cutoff)
    ))

    await db.commit()
    return total_cleaned

@router.post("/cleanup", response_model=CleanupResponse)
async def cleanup_expired_data(
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3),
    admin: User = Depends(require_admin)
):
    """
    Purges data pointers and their associated physical files based on project retention policies.
    """
    cleaned_count = await run_data_purge(db, redis, mongo, s3)
    return {"status": "success", "cleaned_count": cleaned_count}
