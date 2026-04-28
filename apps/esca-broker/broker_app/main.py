from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from broker_app.config import settings
from esca_core.storage.redis_client import RedisClient
from esca_core.storage.mongo_client import MongoClient
from esca_core.storage.s3_client import S3Client
import asyncio
from broker_app.api.mgmt import run_data_purge
from broker_app.api.deps import engine

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = RedisClient(settings.REDIS_URL)
    app.state.mongo = MongoClient(settings.MONGO_URL)
    app.state.s3 = S3Client(
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY
    )
    await app.state.s3.ensure_bucket()
    
    # Start background cleanup task
    async def cleanup_loop():
        while True:
            try:
                from sqlalchemy.ext.asyncio import AsyncSession
                async with AsyncSession(engine) as session:
                    count = await run_data_purge(
                        session, 
                        app.state.redis, 
                        app.state.mongo, 
                        app.state.s3
                    )
                    if count > 0:
                        print(f"Background cleanup: Purged {count} expired pointers.")
            except Exception as e:
                print(f"Background cleanup error: {e}")
            
            await asyncio.sleep(3600)  # Run every hour

    cleanup_task = asyncio.create_task(cleanup_loop())
    
    yield
    
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
        
    await app.state.redis.close()
    app.state.mongo.close()
    # TODO: why not close s3 as well?

app = FastAPI(title="Esca Broker API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from broker_app.api.routes import router
from broker_app.api.mgmt import router as mgmt_router
app.include_router(router, prefix="/esca")
app.include_router(mgmt_router, prefix="/mgmt")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
