"""
Scoped tokens: an API key issues a short-lived credential for one caller scope.

A gateway serving many callers through one Esca project mints a token per caller and
saves and reads that caller's data with it. Esca, not the gateway, then enforces that
no caller sees another's data (see broker_app.api.auth.may_access).
"""
import hashlib
import secrets
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from broker_app.api.auth import SCOPED_TOKEN_PREFIX, _now, get_current_api_key
from broker_app.api.deps import get_db
from esca_core.models import ApiKey, ScopedToken

router = APIRouter(tags=["Scoped tokens"])

MAX_TTL_SECONDS = 24 * 3600


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9:._-]+$",
                       description="Caller scope, e.g. a hash of the gateway's caller identity.")
    ttl_seconds: int = Field(3600, ge=60, le=MAX_TTL_SECONDS)


@router.post("/tokens")
async def issue_token(body: TokenRequest, api_key: ApiKey = Depends(get_current_api_key), db: AsyncSession = Depends(get_db)):
    """Issue a token for one scope of the API key's project. Only API keys can issue tokens."""
    raw = SCOPED_TOKEN_PREFIX + secrets.token_urlsafe(32)
    token = ScopedToken(
        project_id=api_key.project_id,
        api_key_id=api_key.id,
        scope=body.scope,
        token_hash=hashlib.sha256(raw.encode()).hexdigest(),
        expires_at=_now() + timedelta(seconds=body.ttl_seconds),
    )
    response = {"token": raw, "token_id": str(token.id), "scope": token.scope, "expires_at": token.expires_at.isoformat() + "Z"}
    db.add(token)
    await db.commit()
    return response


@router.delete("/tokens/{token_id}")
async def revoke_token(token_id: uuid.UUID, api_key: ApiKey = Depends(get_current_api_key), db: AsyncSession = Depends(get_db)):
    """Revoke a token of the API key's project; it stops working immediately."""
    token = (await db.execute(
        select(ScopedToken).where(ScopedToken.id == token_id, ScopedToken.project_id == api_key.project_id)
    )).scalar_one_or_none()
    if token is None:
        raise HTTPException(status_code=404, detail="Token not found")
    if token.revoked_at is None:
        token.revoked_at = _now()
        await db.commit()
    return {"token_id": str(token_id), "revoked": True}
