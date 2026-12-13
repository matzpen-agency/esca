from fastapi import Security, HTTPException, status, Depends, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from broker_app.api.deps import get_db, get_redis
from esca_core.models import ApiKey, EscaPointer, ScopedToken, User, ProjectMember, ProjectRole
from esca_core.storage.redis_client import RedisClient
import uuid
import datetime
from datetime import timezone, timedelta
import hashlib
from jose import JWTError, jwt
from broker_app.config import settings
from dataclasses import dataclass
from typing import Optional

security = HTTPBearer()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    token_query: Optional[str] = Query(None, alias="token"),
    db: AsyncSession = Depends(get_db)
) -> User:
    token = token or token_query
    if not token:
        # Fallback to HTTPBearer if OAuth2PasswordBearer fails (for manual testing)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    stmt = select(User).where(User.id == uuid.UUID(user_id))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

async def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return user

def require_project_role(required_role: ProjectRole):
    async def _require_project_role(
        project_id: uuid.UUID,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
    ) -> ProjectMember:
        # Admins bypass role checks
        if user.is_admin:
            return ProjectMember(project_id=project_id, user_id=user.id, role=ProjectRole.MANAGER)

        stmt = select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user.id
        )
        result = await db.execute(stmt)
        member = result.scalar_one_or_none()

        if not member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this project"
            )
        
        # Role hierarchy: MANAGER > DEVELOPER > GUEST
        role_hierarchy = {
            ProjectRole.MANAGER: 3,
            ProjectRole.DEVELOPER: 2,
            ProjectRole.GUEST: 1
        }
        
        if role_hierarchy[member.role] < role_hierarchy[required_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {required_role}"
            )
        
        return member
    return _require_project_role

security_optional = HTTPBearer(auto_error=False)

async def get_optional_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security_optional),
    db: AsyncSession = Depends(get_db),
    redis: RedisClient = Depends(get_redis)
) -> Optional[ApiKey]:
    if not credentials or not credentials.credentials:
        return None
        
    token = credentials.credentials
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # simplistic validation: query postgres cache it in redis later
    stmt = select(ApiKey).where(ApiKey.key_hash == token_hash, ApiKey.is_active == True)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

async def get_current_api_key(
    api_key: Optional[ApiKey] = Depends(get_optional_api_key)
) -> ApiKey:
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key",
        )
    return api_key


# --- Caller scopes -----------------------------------------------------------------

SCOPED_TOKEN_PREFIX = "esct_"


@dataclass(frozen=True)
class Principal:
    """
    Who a storage request acts as: a project API key (scope None: the whole project), or
    a scoped token (one caller scope inside the project). Routes use .project_id as they
    used ApiKey.project_id.
    """
    project_id: uuid.UUID
    scope: Optional[str] = None
    api_key_id: Optional[uuid.UUID] = None
    token_id: Optional[uuid.UUID] = None


def _now() -> datetime.datetime:
    return datetime.datetime.now(timezone.utc).replace(tzinfo=None)


async def get_optional_principal(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security_optional),
    db: AsyncSession = Depends(get_db),
) -> Optional[Principal]:
    """A valid API key or scoped token from the Bearer header; None if absent or invalid."""
    if not credentials or not credentials.credentials:
        return None
    token = credentials.credentials
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    if token.startswith(SCOPED_TOKEN_PREFIX):
        # One query: the token must be live and its issuing key still active.
        stmt = (
            select(ScopedToken)
            .join(ApiKey, ApiKey.id == ScopedToken.api_key_id)
            .where(
                ScopedToken.token_hash == token_hash,
                ScopedToken.revoked_at.is_(None),
                ScopedToken.expires_at > _now(),
                ApiKey.is_active == True,  # noqa: E712
            )
        )
        scoped = (await db.execute(stmt)).scalar_one_or_none()
        if scoped is None:
            return None
        return Principal(project_id=scoped.project_id, scope=scoped.scope, api_key_id=scoped.api_key_id, token_id=scoped.id)
    stmt = select(ApiKey).where(ApiKey.key_hash == token_hash, ApiKey.is_active == True)  # noqa: E712
    api_key = (await db.execute(stmt)).scalar_one_or_none()
    return Principal(project_id=api_key.project_id, api_key_id=api_key.id) if api_key else None


async def get_current_principal(principal: Optional[Principal] = Depends(get_optional_principal)) -> Principal:
    if principal is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid, expired or revoked credentials")
    return principal


def may_access(pointer: EscaPointer, principal: Optional[Principal]) -> bool:
    """
    Whether a principal may see a pointer. A scoped token sees only its own scope's
    pointers in its project; a scoped pointer is visible only to its scope and to the
    owning project's API keys. Unscoped pointers keep their original rules (reads open
    by id; writes checked by project in the route).
    """
    if principal is not None and principal.scope is not None:
        return pointer.project_id == principal.project_id and pointer.scope == principal.scope
    if pointer.scope is not None:
        return principal is not None and pointer.project_id == principal.project_id
    return True
