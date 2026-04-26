from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from app.api.deps import get_db, get_redis, get_mongo, get_s3
from app.api.auth import get_current_api_key
from esca_core.models import ApiKey, EscaPointer, Project
import uuid
import json
from esca_core.utils import validate_json_schema, json_to_markdown, json_diff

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

# Advanced Actions

@router.post("/{esca_id}/query")
async def query_data(
    esca_id: uuid.UUID,
    payload: dict,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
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
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    if pointer.tier != "s3":
        raise HTTPException(status_code=400, detail="Profiling is only supported for S3 (Tier 3) Parquet/CSV files.")
    
    result = await s3.profile_columns(pointer.physical_location)
    return {"profile": result}

@router.post("/{esca_id}/search")
async def search_data(
    esca_id: uuid.UUID,
    payload: dict,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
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
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    if pointer.tier != "mongo":
        raise HTTPException(status_code=400, detail="Projection is only supported for Mongo (Tier 2) documents.")
    
    fields = payload.get("fields", [])
    result = await mongo.project_fields(pointer.physical_location, fields)
    return {"result": result}

@router.post("/{esca_id}/patch")
async def patch_data(
    esca_id: uuid.UUID,
    payload: dict,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    if pointer.tier != "mongo":
        raise HTTPException(status_code=400, detail="Patching is only supported for Mongo (Tier 2) documents.")
    
    patch = payload.get("patch")
    if not patch:
        raise HTTPException(status_code=400, detail="Missing 'patch' in payload")
    
    await mongo.patch_document(pointer.physical_location, patch)
    return {"status": "success"}

@router.post("/{esca_id}/slice")
async def slice_data(
    esca_id: uuid.UUID,
    payload: dict,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    if pointer.tier != "mongo":
        raise HTTPException(status_code=400, detail="Slicing is only supported for Mongo (Tier 2) documents.")
    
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
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    if pointer.tier != "mongo":
        raise HTTPException(status_code=400, detail="Aggregation is only supported for Mongo (Tier 2) documents.")
    
    pipeline = payload.get("pipeline", [])
    result = await mongo.aggregate(pipeline, key=pointer.physical_location)
    return {"result": result}

@router.post("/{esca_id}/validate")
async def validate_data(
    esca_id: uuid.UUID,
    payload: dict,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    
    # Fetch data from the correct tier
    data_bytes = None
    if pointer.tier == "redis":
        data_bytes = await redis.get_payload(pointer.physical_location)
    elif pointer.tier == "mongo":
        data_bytes = await mongo.get_payload(pointer.physical_location)
    elif pointer.tier == "s3":
        data_bytes = await s3.get_payload(pointer.physical_location)
    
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
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    mongo = Depends(get_mongo),
    s3 = Depends(get_s3)
):
    pointer = await _get_pointer(esca_id, api_key.project_id, db)
    fields = payload.get("fields")
    
    # Fetch data from the correct tier
    data_bytes = None
    if pointer.tier == "redis":
        data_bytes = await redis.get_payload(pointer.physical_location)
    elif pointer.tier == "mongo":
        data_bytes = await mongo.get_payload(pointer.physical_location)
    elif pointer.tier == "s3":
        data_bytes = await s3.get_payload(pointer.physical_location)
    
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
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
    mongo = Depends(get_mongo)
):
    pointer1 = await _get_pointer(esca_id, api_key.project_id, db)
    other_id = payload.get("other_id")
    if not other_id:
        raise HTTPException(status_code=400, detail="Missing 'other_id'")
    
    pointer2 = await _get_pointer(uuid.UUID(other_id), api_key.project_id, db)
    
    doc1 = json.loads(await mongo.get_payload(pointer1.physical_location))
    doc2 = json.loads(await mongo.get_payload(pointer2.physical_location))
    
    diff = json_diff(doc1, doc2)
    return {"diff": diff}

async def _get_pointer(esca_id: uuid.UUID, project_id: int, db: AsyncSession) -> EscaPointer:
    stmt = select(EscaPointer).where(
        EscaPointer.esca_id == esca_id, 
        EscaPointer.project_id == project_id
    )
    result = await db.execute(stmt)
    pointer = result.scalar_one_or_none()
    if not pointer:
        raise HTTPException(status_code=404, detail="Pointer not found")
    return pointer
