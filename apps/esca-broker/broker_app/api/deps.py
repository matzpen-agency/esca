from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from fastapi import Request
from broker_app.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False)

async def get_db():
    async with AsyncSession(engine) as session:
        yield session

def get_redis(request: Request):
    return request.app.state.redis

def get_mongo(request: Request):
    return request.app.state.mongo

def get_s3(request: Request):
    return request.app.state.s3
