from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/esca"
    REDIS_URL: str = "redis://localhost:6379/0"
    MONGO_URL: str = "mongodb://localhost:27017"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    AWS_ACCESS_KEY_ID: str = "minioadmin"
    AWS_SECRET_ACCESS_KEY: str = "minioadmin"
    
    CA_CERT_PATH: Optional[str] = None
    MONGO_TLS_CERT_KEY_FILE: Optional[str] = None
    PG_TLS_CERT_FILE: Optional[str] = None
    PG_TLS_KEY_FILE: Optional[str] = None
    
    MIN_RETENTION_HOURS: int = 1
    MAX_RETENTION_HOURS: int = 168  # 7 days
    
    # Auth settings
    JWT_SECRET: str = "supersecret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # SSO settings
    ENABLE_KEYCLOAK: bool = False
    KEYCLOAK_URL: Optional[str] = None
    KEYCLOAK_CLIENT_ID: Optional[str] = None
    KEYCLOAK_CLIENT_SECRET: Optional[str] = None
    
    ENABLE_GOOGLE: bool = False
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    GOOGLE_CONF_URL: str = "https://accounts.google.com/.well-known/openid-configuration"
    
    FRONTEND_URL: str = "http://localhost:5173"

settings = Settings()
