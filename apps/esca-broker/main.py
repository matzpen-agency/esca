from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from esca_core.storage.redis_client import RedisClient
from esca_core.storage.mongo_client import MongoClient
from esca_core.storage.s3_client import S3Client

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
    yield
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

from app.api.routes import router
app.include_router(router, prefix="/esca")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
