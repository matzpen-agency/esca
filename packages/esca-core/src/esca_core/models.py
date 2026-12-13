import uuid
from typing import Any, Optional
from datetime import datetime
from sqlmodel import Field, SQLModel, Column
from sqlalchemy import JSON, BigInteger, ForeignKey, Uuid
from datetime import timezone
from enum import Enum

class ProjectRole(str, Enum):
    MANAGER = "manager"
    DEVELOPER = "developer"
    GUEST = "guest"

class Project(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(index=True, unique=True)
    quota_bytes: int = Field(default=1073741824, sa_column=Column(BigInteger, nullable=False, server_default="1073741824"))  # Default 1GB
    retention_hours: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class User(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(index=True, unique=True)
    full_name: Optional[str] = None
    is_admin: bool = Field(default=False)
    sso_id: str = Field(index=True)  # 'sub' from OIDC
    provider: str = Field()  # 'google' or 'keycloak'
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class ProjectMember(SQLModel, table=True):
    project_id: uuid.UUID = Field(foreign_key="project.id", primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user.id", primary_key=True)
    role: ProjectRole = Field(default=ProjectRole.DEVELOPER)
    added_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class ApiKey(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id")
    user_id: Optional[uuid.UUID] = Field(default=None, foreign_key="user.id")
    key_hash: str = Field(index=True, unique=True)  # Store hashed keys, not raw
    label: str = Field(default="Default Key")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    last_used: Optional[datetime] = Field(default=None)

class EscaPointer(SQLModel, table=True):
    esca_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id")
    tier: str = Field(index=True)  # e.g., 'redis', 'mongo', 's3'
    physical_location: str = Field()  # Key/Path to object
    size_bytes: int = Field(default=0, sa_column=Column(BigInteger))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    content_type: str = Field(default="application/octet-stream")
    # None = kept until the project's retention policy (if any) purges it.
    expires_at: Optional[datetime] = Field(default=None, index=True)
    # Caller-supplied provenance (e.g. source tool, trace id); small, never the payload.
    meta: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False, server_default="{}"))
    # Set on pointers derived from another one (select, transform, patch, sql); the parent is never modified.
    parent_id: Optional[uuid.UUID] = Field(default=None, index=True)
    # The caller scope that owns the pointer, when it was saved with a scoped token: only
    # tokens of that scope (and the owning project's API keys) can read, derive or delete it.
    scope: Optional[str] = Field(default=None, index=True, max_length=128)


class ScopedToken(SQLModel, table=True):
    """
    A short-lived credential an API key issues for one caller scope inside its project
    (e.g. one end user of a gateway). Data saved with it is visible to that scope only.
    Stored hashed; invalid once expired, revoked, or when its issuing key is inactive or deleted.
    """
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", index=True)
    api_key_id: uuid.UUID = Field(sa_column=Column(Uuid, ForeignKey("apikey.id", ondelete="CASCADE"), nullable=False, index=True))
    scope: str = Field(index=True, max_length=128)
    token_hash: str = Field(index=True, unique=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    expires_at: datetime = Field(index=True)
    revoked_at: Optional[datetime] = Field(default=None)

# --- API Schemas ---

class UserRead(SQLModel):
    id: uuid.UUID
    email: str
    full_name: Optional[str]
    is_admin: bool
    provider: str
    created_at: datetime

class ProjectMemberRead(SQLModel):
    user_id: uuid.UUID
    email: str
    full_name: Optional[str]
    role: ProjectRole
    added_at: datetime
