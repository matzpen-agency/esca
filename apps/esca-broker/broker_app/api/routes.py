from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from broker_app.api.deps import get_db, get_redis, get_mongo, get_s3
from broker_app.api.auth import Principal, get_current_principal, get_optional_principal, may_access
from esca_core.models import EscaPointer, Project
from typing import Optional
from datetime import datetime, timedelta, timezone
import uuid
import json
from esca_core.utils import validate_json_schema, json_to_markdown, json_diff
from broker_app.api.logic import commit_or_discard, discard_payload, get_payload_from_tier, store_payload_in_tier

router = APIRouter(tags=["Storage"])

@router.post("/save")
async def save_data(
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    payload: bytes = await request.body()
    size_bytes = len(payload)
    content_type, ttl_seconds, meta = _parse_save_headers(request)

    stmt = select(Project).where(Project.id == principal.project_id)
    project_result = await db.execute(stmt)
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if size_bytes > project.quota_bytes:
        raise HTTPException(status_code=413, detail="Payload exceeds project hard quota limit")

    expires_at = _expiry(ttl_seconds, project.retention_hours)

    esca_id = uuid.uuid4()
    key_path = str(esca_id)
    tier = await store_payload_in_tier(key_path, payload, redis, mongo, s3)

    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=project.id,
        tier=tier,
        physical_location=key_path,
        size_bytes=size_bytes,
        content_type=content_type,
        expires_at=expires_at,
        meta=meta,
        scope=principal.scope,
    )
    db.add(pointer)
    await commit_or_discard(db, tier, key_path, redis, mongo, s3)

    return {
        "esca_id": str(esca_id),
        "tier": tier,
        "size_bytes": size_bytes,
        "content_type": content_type,
        "expires_at": expires_at.isoformat() + "Z" if expires_at else None,
    }


MAX_META_BYTES = 4096


def _parse_save_headers(request: Request) -> tuple[str, Optional[int], dict]:
    """Content type, TTL and provenance metadata a caller may attach to a save."""
    content_type = request.headers.get("content-type") or "application/octet-stream"

    ttl_header = request.headers.get("x-esca-ttl-seconds")
    ttl_seconds = None
    if ttl_header is not None:
        if not ttl_header.isdigit() or int(ttl_header) <= 0:
            raise HTTPException(status_code=400, detail="X-Esca-TTL-Seconds must be a positive integer")
        ttl_seconds = int(ttl_header)

    meta_header = request.headers.get("x-esca-meta")
    meta = {}
    if meta_header is not None:
        if len(meta_header.encode()) > MAX_META_BYTES:
            raise HTTPException(status_code=400, detail=f"X-Esca-Meta must be at most {MAX_META_BYTES} bytes")
        try:
            meta = json.loads(meta_header)
        except json.JSONDecodeError:
            meta = None
        if not isinstance(meta, dict):
            raise HTTPException(status_code=400, detail="X-Esca-Meta must be a JSON object")
    return content_type, ttl_seconds, meta


def _expiry(ttl_seconds: Optional[int], retention_hours: Optional[int]) -> Optional[datetime]:
    """The earlier of the caller's TTL and the project's retention, if either is set."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    candidates = []
    if ttl_seconds is not None:
        candidates.append(now + timedelta(seconds=ttl_seconds))
    if retention_hours is not None:
        candidates.append(now + timedelta(hours=retention_hours))
    return min(candidates) if candidates else None

@router.get("/{esca_id}")
async def get_data(
    esca_id: uuid.UUID,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")

    data = await get_payload_from_tier(pointer, redis, mongo, s3)

    if data is None:
        raise HTTPException(status_code=404, detail="Physical payload not found")

    return Response(content=data, media_type=pointer.content_type or "application/octet-stream")
@router.get("/{esca_id}/url")
async def get_presigned_url(
    esca_id: uuid.UUID,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")

    if pointer.tier != "s3":
        raise HTTPException(
            status_code=400, 
            detail="Presigned URLs are only available for Tier 3 (S3) payloads. Use the standard GET endpoint for smaller tiers."
        )

    url = await s3.generate_presigned_url(pointer.physical_location)
    return {"url": url}

# Advanced Actions

@router.post("/{esca_id}/query")
async def query_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    if pointer.tier != "s3":
        raise HTTPException(status_code=400, detail="SQL Query is only supported for S3 (Tier 3) Parquet/CSV files.")
    
    sql = payload.get("sql")
    if not sql:
        raise HTTPException(status_code=400, detail="Missing 'sql' in payload")
    
    result = await s3.query_sql(pointer.physical_location, sql)
    return {"result": result}

@router.get("/{esca_id}/profile")
async def profile_data(
    esca_id: uuid.UUID,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    if pointer.tier != "s3":
        raise HTTPException(status_code=400, detail="Profiling is only supported for S3 (Tier 3) Parquet/CSV files.")
    
    result = await s3.profile_columns(pointer.physical_location)
    return {"profile": result}

@router.post("/{esca_id}/search")
async def search_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    if pointer.tier != "s3":
        raise HTTPException(status_code=400, detail="Regex search is only supported for S3 (Tier 3) files.")
    
    pattern = payload.get("pattern")
    if not pattern:
        raise HTTPException(status_code=400, detail="Missing 'pattern' in payload")
    
    result = await s3.regex_search(pointer.physical_location, pattern)
    return {"matches": result}

@router.post("/{esca_id}/project")
async def project_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    if pointer.tier != "mongo" or mongo is None:
        raise HTTPException(status_code=400, detail="Projection is only supported for Mongo (Tier 2) documents, or Mongo is disabled.")
    
    fields = payload.get("fields", [])
    result = await mongo.project_fields(pointer.physical_location, fields)
    return {"result": result}

@router.post("/{esca_id}/patch")
async def patch_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Principal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=True)
    if pointer.scope is not None:
        # Scoped data is immutable (other refs and derived pointers rely on it); derive instead.
        raise HTTPException(status_code=409, detail="Scoped data cannot be patched in place; use POST /storage/{esca_id}/derive with op=json_patch.")
    if pointer.tier != "mongo" or mongo is None:
        raise HTTPException(status_code=400, detail="Patching is only supported for Mongo (Tier 2) documents, or Mongo is disabled.")
    
    patch = payload.get("patch")
    if not patch:
        raise HTTPException(status_code=400, detail="Missing 'patch' in payload")
    
    await mongo.patch_document(pointer.physical_location, patch)
    return {"status": "success"}

@router.post("/{esca_id}/slice")
async def slice_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=True)
    if pointer.tier != "mongo" or mongo is None:
        raise HTTPException(status_code=400, detail="Slicing is only supported for Mongo (Tier 2) documents, or Mongo is disabled.")
    
    field = payload.get("field")
    start = payload.get("start", 0)
    end = payload.get("end", 10)
    filter_query = payload.get("filter")
    
    result = await mongo.slice_array(pointer.physical_location, field, start, end, filter_query)
    return {"result": result}

@router.post("/{esca_id}/aggregate")
async def aggregate_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    if pointer.tier != "mongo" or mongo is None:
        raise HTTPException(status_code=400, detail="Aggregation is only supported for Mongo (Tier 2) documents, or Mongo is disabled.")
    
    pipeline = payload.get("pipeline", [])
    result = await mongo.aggregate(pipeline, key=pointer.physical_location)
    return {"result": result}

@router.post("/{esca_id}/validate")
async def validate_data(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    
    # Fetch data from the correct tier
    data_bytes = await get_payload_from_tier(pointer, redis, mongo, s3)
    
    if not data_bytes:
        raise HTTPException(status_code=404, detail="Document not found")
    
    schema = payload.get("schema")
    
    try:
        data = json.loads(data_bytes)
        validate_json_schema(data, schema)
        return {"valid": True}
    except Exception as e:
        return {"valid": False, "error": str(e)}

@router.post("/{esca_id}/markdown")
async def to_markdown(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    fields = payload.get("fields")
    
    # Fetch data from the correct tier
    data_bytes = await get_payload_from_tier(pointer, redis, mongo, s3)
    
    if not data_bytes:
        raise HTTPException(status_code=404, detail="Data not found in storage tier")
        
    try:
        data = json.loads(data_bytes)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Data is not valid JSON")
    
    md = json_to_markdown(data, fields)
    return {"markdown": md}

@router.post("/{esca_id}/diff")
async def diff_docs(
    esca_id: uuid.UUID,
    payload: dict,
    principal: Optional[Principal] = Depends(get_optional_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    pointer1 = await _get_pointer(esca_id, principal, db, require_write=False)
    other_id = payload.get("other_id")
    if not other_id:
        raise HTTPException(status_code=400, detail="Missing 'other_id'")
    
    pointer2 = await _get_pointer(uuid.UUID(other_id), principal, db, require_write=False)
    
    # Tier-agnostic JSON fetching
    data1 = await get_payload_from_tier(pointer1, redis, mongo, s3)
    data2 = await get_payload_from_tier(pointer2, redis, mongo, s3)
    
    if not data1 or not data2:
        raise HTTPException(status_code=404, detail="One or both documents not found in storage")

    try:
        doc1 = json.loads(data1)
        doc2 = json.loads(data2)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="One or both documents are not valid JSON")
    
    diff = json_diff(doc1, doc2)
    return {"diff": diff}

@router.post("/{esca_id}/copy")
async def copy_data(
    esca_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    # 1. Get original pointer (read access is enough; scoped pointers only to their scope)
    pointer = await _get_pointer(esca_id, principal, db, require_write=False)
    
    # 2. We need to create a new pointer in the user's project
    stmt = select(Project).where(Project.id == principal.project_id)
    project_result = await db.execute(stmt)
    project = project_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if pointer.size_bytes > project.quota_bytes:
        raise HTTPException(status_code=413, detail="Payload exceeds project hard quota limit")

    new_esca_id = uuid.uuid4()
    new_key_path = str(new_esca_id)
    
    # 3. Copy physical payload
    data = await get_payload_from_tier(pointer, redis, mongo, s3)
    if not data:
        raise HTTPException(status_code=404, detail="Original physical payload not found")
        
    if pointer.tier == "redis" and redis:
        await redis.set_payload(new_key_path, data)
    elif pointer.tier == "mongo" and mongo:
        await mongo.set_payload(new_key_path, data)
    elif pointer.tier == "s3" and s3:
        await s3.set_payload(new_key_path, data)
    else:
        raise HTTPException(status_code=500, detail="Target tier is not available")

    new_pointer = EscaPointer(
        esca_id=new_esca_id,
        project_id=project.id,
        tier=pointer.tier,
        physical_location=new_key_path,
        size_bytes=pointer.size_bytes,
        content_type=pointer.content_type,
        expires_at=pointer.expires_at,
        meta=pointer.meta,
        scope=principal.scope,
    )
    # Read before commit: the commit expires new_pointer, and reloading it here would
    # need IO outside the async session (MissingGreenlet, HTTP 500).
    response = {"esca_id": str(new_esca_id), "tier": new_pointer.tier, "size_bytes": new_pointer.size_bytes}
    db.add(new_pointer)
    await commit_or_discard(db, new_pointer.tier, new_key_path, redis, mongo, s3)
    return response


@router.delete("/{esca_id}")
async def delete_data(
    esca_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    """Delete a pointer and its payload: a scoped token only its own scope's, an API key its project's."""
    pointer = await _get_pointer(esca_id, principal, db, require_write=True, allow_expired=True)
    tier, location = pointer.tier, pointer.physical_location
    await db.delete(pointer)
    await db.commit()
    await discard_payload(tier, location, redis, mongo, s3)
    return {"esca_id": str(esca_id), "deleted": True}


async def _get_pointer(esca_id: uuid.UUID, principal: Optional[Principal], db: AsyncSession, require_write: bool = False, allow_expired: bool = False) -> EscaPointer:
    stmt = select(EscaPointer).where(EscaPointer.esca_id == esca_id)
    
    if require_write:
        if not principal:
            raise HTTPException(status_code=401, detail="API key required for write operations")
        stmt = stmt.where(EscaPointer.project_id == principal.project_id)
        
    result = await db.execute(stmt)
    pointer = result.scalar_one_or_none()
    # Another scope's pointer is reported exactly like a missing one, so ids cannot be probed.
    if not pointer or not may_access(pointer, principal):
        raise HTTPException(status_code=404, detail="Pointer not found")
    # Expired but not yet purged: distinct from 404 so callers know to regenerate the data.
    if not allow_expired and pointer.expires_at is not None and pointer.expires_at <= datetime.now(timezone.utc).replace(tzinfo=None):
        raise HTTPException(status_code=410, detail="Pointer expired")
    return pointer
