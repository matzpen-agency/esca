from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from app.api.deps import get_db, get_redis, get_mongo, get_s3
from app.api.auth import get_current_api_key
from esca_core.models import ApiKey, EscaPointer, Project
import uuid

router = APIRouter()

@router.post("/save")
async def save_data(
    request: Request,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    payload: bytes = await request.body()
    size_bytes = len(payload)
    
    stmt = select(Project).where(Project.id == api_key.project_id)
    project_result = await db.execute(stmt)
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if size_bytes > project.quota_bytes:
        raise HTTPException(status_code=413, detail="Payload exceeds project hard quota limit")

    esca_id = uuid.uuid4()
    key_path = str(esca_id)
    
    # Tier logic
    if size_bytes < 1_000_000:
        await redis.set_payload(key_path, payload)
        tier = "redis"
    elif size_bytes <= 50_000_000:
        await mongo.set_payload(key_path, payload)
        tier = "mongo"
    else:
        await s3.set_payload(key_path, payload)
        tier = "s3"

    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=project.id,
        tier=tier,
        physical_location=key_path,
        size_bytes=size_bytes
    )
    db.add(pointer)
    await db.commit()
    
    return {"esca_id": str(esca_id), "tier": tier, "size_bytes": size_bytes}

@router.get("/{esca_id}")
async def get_data(
    esca_id: uuid.UUID,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    stmt = select(EscaPointer).where(
        EscaPointer.esca_id == esca_id, 
        EscaPointer.project_id == api_key.project_id
    )
    result = await db.execute(stmt)
    pointer = result.scalar_one_or_none()
    
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")

    data = None
    if pointer.tier == "redis":
        data = await redis.get_payload(pointer.physical_location)
    elif pointer.tier == "mongo":
        data = await mongo.get_payload(pointer.physical_location)
    elif pointer.tier == "s3":
        data = await s3.get_payload(pointer.physical_location)

    if data is None:
        raise HTTPException(status_code=404, detail="Physical payload not found")

    return Response(content=data, media_type="application/octet-stream")
@router.get("/{esca_id}/url")
async def get_presigned_url(
    esca_id: uuid.UUID,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    stmt = select(EscaPointer).where(
        EscaPointer.esca_id == esca_id, 
        EscaPointer.project_id == api_key.project_id
    )
    result = await db.execute(stmt)
    pointer = result.scalar_one_or_none()
    
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")

    if pointer.tier != "s3":
        raise HTTPException(
            status_code=400, 
            detail="Presigned URLs are only available for Tier 3 (S3) payloads. Use the standard GET endpoint for smaller tiers."
        )

    url = await s3.generate_presigned_url(pointer.physical_location)
    return {"url": url}
