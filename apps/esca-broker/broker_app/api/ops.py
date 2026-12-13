"""
Tier-independent read and derive operations on a stored pointer.

Unlike the older /query, /search, /project, /slice and /aggregate routes, these work
the same on every storage tier, bound every response, and return typed errors
({"code", "message"}). They require an API key of the pointer's own project, or a
scoped token of the pointer's own scope.

Derive never modifies a pointer: it stores the result as a new pointer whose
parent_id is the source and which expires with it.
"""
import asyncio
import json
import uuid
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from broker_app.api.auth import Principal, get_current_principal
from broker_app.api.deps import get_db, get_mongo, get_redis, get_s3
from broker_app.api.logic import commit_or_discard, get_payload_from_tier, store_payload_in_tier
from broker_app.api.routes import _get_pointer
from esca_core.models import EscaPointer, Project
from esca_core.ops import documents
from esca_core.ops.documents import OpError

router = APIRouter(tags=["Operations"])

MAX_BYTES = documents.MAX_RESPONSE_BYTES


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SelectRequest(_Request):
    path: str = "$"
    max_bytes: int = Field(MAX_BYTES, ge=1, le=50_000_000)


class PeekRequest(_Request):
    path: Optional[str] = None
    cursor: int = Field(0, ge=0)
    limit: int = Field(50, ge=1, le=500)
    max_bytes: int = Field(32_000, ge=100, le=MAX_BYTES)


class FindRequest(_Request):
    pattern: str = Field(min_length=1, max_length=500)
    path: Optional[str] = None
    max_matches: int = Field(50, ge=1, le=500)


class SqlRequest(_Request):
    sql: str = Field(min_length=1, max_length=10_000)
    path: Optional[str] = None
    max_rows: int = Field(200, ge=1, le=1000)
    max_bytes: int = Field(MAX_BYTES, ge=100, le=MAX_BYTES)


class DeriveRequest(_Request):
    op: Literal["select", "jmespath", "json_patch", "sql"]
    expression: Any = Field(description="JSONPath, JMESPath, JSON Patch operations, or SQL, per op.")
    path: Optional[str] = Field(None, description="For op=sql: the array of records to query.")


async def _document(esca_id: uuid.UUID, principal: Principal, db, redis, mongo, s3) -> tuple[EscaPointer, documents.Document]:
    # require_write=True restricts access to pointers of the caller's own project (and scope).
    pointer = await _get_pointer(esca_id, principal, db, require_write=True)
    raw = await get_payload_from_tier(pointer, redis, mongo, s3)
    if raw is None:
        raise HTTPException(status_code=404, detail={"code": "REF_NOT_FOUND", "message": "The stored payload no longer exists."})
    return pointer, await _run(documents.load, raw, pointer.content_type)


async def _run(function, *args, **kwargs):
    """Run a CPU-bound operation off the event loop, mapping OpError to an HTTP error."""
    try:
        return await asyncio.to_thread(function, *args, **kwargs)
    except OpError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message})


def _json(payload: dict[str, Any]) -> Response:
    """Serialize once with json, bypassing FastAPI's jsonable_encoder (~250 ms for a 5 MB value)."""
    return Response(content=json.dumps(payload, ensure_ascii=False, separators=(",", ":")), media_type="application/json")


@router.get("/{esca_id}/describe")
async def describe(esca_id: uuid.UUID, principal: Principal = Depends(get_current_principal), db: AsyncSession = Depends(get_db), redis=Depends(get_redis), mongo=Depends(get_mongo), s3=Depends(get_s3)):
    pointer, document = await _document(esca_id, principal, db, redis, mongo, s3)
    described = await _run(documents.describe, document)
    return _json({"esca_id": str(esca_id), "expires_at": _iso(pointer.expires_at), "parent_id": _str(pointer.parent_id), **described})


@router.post("/{esca_id}/select")
async def select_value(esca_id: uuid.UUID, body: SelectRequest, principal: Principal = Depends(get_current_principal), db: AsyncSession = Depends(get_db), redis=Depends(get_redis), mongo=Depends(get_mongo), s3=Depends(get_s3)):
    _, document = await _document(esca_id, principal, db, redis, mongo, s3)
    encoded = await _run(documents.select_json, document, body.path, body.max_bytes)
    return Response(content=b'{"value":' + encoded + b"}", media_type="application/json")


@router.post("/{esca_id}/peek")
async def peek(esca_id: uuid.UUID, body: PeekRequest, principal: Principal = Depends(get_current_principal), db: AsyncSession = Depends(get_db), redis=Depends(get_redis), mongo=Depends(get_mongo), s3=Depends(get_s3)):
    _, document = await _document(esca_id, principal, db, redis, mongo, s3)
    return _json(await _run(documents.peek, document, body.path, body.cursor, body.limit, body.max_bytes))


@router.post("/{esca_id}/find")
async def find(esca_id: uuid.UUID, body: FindRequest, principal: Principal = Depends(get_current_principal), db: AsyncSession = Depends(get_db), redis=Depends(get_redis), mongo=Depends(get_mongo), s3=Depends(get_s3)):
    _, document = await _document(esca_id, principal, db, redis, mongo, s3)
    return _json(await _run(documents.find, document, body.pattern, body.path, body.max_matches))


@router.post("/{esca_id}/sql")
async def run_sql(esca_id: uuid.UUID, body: SqlRequest, principal: Principal = Depends(get_current_principal), db: AsyncSession = Depends(get_db), redis=Depends(get_redis), mongo=Depends(get_mongo), s3=Depends(get_s3)):
    _, document = await _document(esca_id, principal, db, redis, mongo, s3)
    return _json(await _run(documents.sql, document, body.sql, body.path, body.max_rows, body.max_bytes))


@router.post("/{esca_id}/derive")
async def derive(esca_id: uuid.UUID, body: DeriveRequest, principal: Principal = Depends(get_current_principal), db: AsyncSession = Depends(get_db), redis=Depends(get_redis), mongo=Depends(get_mongo), s3=Depends(get_s3)):
    parent, document = await _document(esca_id, principal, db, redis, mongo, s3)
    value = await _run(documents.derive, document, body.op, body.expression, body.path)
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    project = (await db.execute(select(Project).where(Project.id == principal.project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if len(payload) > project.quota_bytes:
        raise HTTPException(status_code=413, detail={"code": "RESULT_TOO_LARGE", "message": "The derived value exceeds the project quota."})

    new_id = uuid.uuid4()
    tier = await store_payload_in_tier(str(new_id), payload, redis, mongo, s3)
    expression = body.expression if isinstance(body.expression, str) else json.dumps(body.expression)
    pointer = EscaPointer(
        esca_id=new_id,
        project_id=project.id,
        tier=tier,
        physical_location=str(new_id),
        size_bytes=len(payload),
        content_type="application/json",
        expires_at=parent.expires_at,
        meta={**(parent.meta or {}), "derived_by": body.op, "expression": expression[:1000], "parent": str(parent.esca_id)},
        parent_id=parent.esca_id,
        scope=parent.scope,  # derived data belongs to whoever owns its source
    )
    # Read before commit: the commit expires loaded objects, and reloading them here would
    # need IO outside the async session (MissingGreenlet).
    response = {
        "esca_id": str(new_id),
        "parent_id": str(parent.esca_id),
        "tier": tier,
        "size_bytes": len(payload),
        "content_type": "application/json",
        "expires_at": _iso(parent.expires_at),
    }
    db.add(pointer)
    await commit_or_discard(db, tier, str(new_id), redis, mongo, s3)
    return response


def _iso(value) -> Optional[str]:
    return value.isoformat() + "Z" if value else None


def _str(value) -> Optional[str]:
    return str(value) if value else None
