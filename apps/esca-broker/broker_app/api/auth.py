from fastapi import Security, HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from broker_app.api.deps import get_db, get_redis
from esca_core.models import ApiKey
from esca_core.storage.redis_client import RedisClient
import datetime
from datetime import timezone
import hashlib

security = HTTPBearer()

async def get_current_api_key(
    credentials: HTTPAuthorizationCredentials = Security(security),
    db: AsyncSession = Depends(get_db),
    redis: RedisClient = Depends(get_redis)
) -> ApiKey:
    token = credentials.credentials
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # simplistic validation: query postgres cache it in redis later
    stmt = select(ApiKey).where(ApiKey.key_hash == token_hash, ApiKey.is_active == True)
    result = await db.execute(stmt)
    db_key = result.scalar_one_or_none()
    
    if not db_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key",
        )
    
    return db_key
