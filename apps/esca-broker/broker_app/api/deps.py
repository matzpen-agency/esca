from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from fastapi import Request
from broker_app.config import settings
import ssl

engine_kwargs = {"echo": False}

def get_pg_ssl_config():
    mode = settings.POSTGRES_SSL_MODE
    if mode == "disable":
        return False
    if mode in ["allow", "prefer", "require"]:
        return mode
    
    # For verify-ca and verify-full, or if explicit certs are provided, use SSLContext
    if mode in ["verify-ca", "verify-full"] or settings.PG_TLS_CERT_FILE:
        ssl_context = ssl.create_default_context(cafile=settings.CA_CERT_PATH)
        if mode == "verify-ca":
            ssl_context.check_hostname = False
        
        if settings.PG_TLS_CERT_FILE and settings.PG_TLS_KEY_FILE:
            ssl_context.load_cert_chain(
                certfile=settings.PG_TLS_CERT_FILE, 
                keyfile=settings.PG_TLS_KEY_FILE
            )
        return ssl_context
    
    return mode

engine_kwargs["connect_args"] = {"ssl": get_pg_ssl_config()}

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

async def get_db():
    async with AsyncSession(engine) as session:
        yield session

def get_redis(request: Request):
    return request.app.state.redis

def get_mongo(request: Request):
    return request.app.state.mongo

def get_s3(request: Request):
    return request.app.state.s3
