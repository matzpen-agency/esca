import uuid
from typing import Optional
from datetime import datetime
from sqlmodel import Field, SQLModel
from datetime import timezone

class Project(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(index=True, unique=True)
    quota_bytes: int = Field(default=1073741824)  # Default 1GB
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ApiKey(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id")
    key_hash: str = Field(index=True, unique=True)  # Store hashed keys, not raw
    label: str = Field(default="Default Key")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_used: Optional[datetime] = Field(default=None)

class EscaPointer(SQLModel, table=True):
    esca_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id")
    tier: str = Field(index=True)  # e.g., 'redis', 'mongo', 's3'
    physical_location: str = Field()  # Key/Path to object
    size_bytes: int = Field(default=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
