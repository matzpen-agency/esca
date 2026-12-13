from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/esca"
    REDIS_URL: Optional[str] = None
    REDIS_USERNAME: Optional[str] = None
    REDIS_PASSWORD: Optional[str] = None
    REDIS_SSL: bool = True
    REDIS_VERIFY_SSL: bool = True
    REDIS_KEY_PREFIX: Optional[str] = None
    
    MONGO_URL: Optional[str] = None
    # Store JSON payloads as native Mongo documents (needed only by the legacy /project,
    # /slice, /aggregate and /patch routes). Off: payloads are kept byte for byte, faster.
    MONGO_NATIVE_JSON: bool = False
    S3_ENDPOINT_URL: Optional[str] = None
    S3_VERIFY_SSL: bool = True
    AWS_ACCESS_KEY_ID: str = "minioadmin"
    AWS_SECRET_ACCESS_KEY: str = "minioadmin"
    
    CA_CERT_PATH: Optional[str] = None
    MONGO_TLS_CERT_KEY_FILE: Optional[str] = None
    PG_TLS_CERT_FILE: Optional[str] = None
    PG_TLS_KEY_FILE: Optional[str] = None
    POSTGRES_SSL_MODE: str = "prefer"
    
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
    KEYCLOAK_VERIFY_SSL: bool = True
    
    ENABLE_GOOGLE: bool = False
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    GOOGLE_CONF_URL: str = "https://accounts.google.com/.well-known/openid-configuration"
    
    FRONTEND_URL: str = "http://localhost:5173"
    SSO_REDIRECT_URI: Optional[str] = None

    @property
    def keycloak_configured(self) -> bool:
        return all([
            self.ENABLE_KEYCLOAK,
            self.KEYCLOAK_URL,
            self.KEYCLOAK_CLIENT_ID,
            self.KEYCLOAK_CLIENT_SECRET
        ])

    @property
    def google_configured(self) -> bool:
        return all([
            self.ENABLE_GOOGLE,
            self.GOOGLE_CLIENT_ID,
            self.GOOGLE_CLIENT_SECRET,
            self.GOOGLE_CONF_URL
        ])

settings = Settings()
