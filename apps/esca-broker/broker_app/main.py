from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import sqlalchemy as sa
from broker_app.config import settings
from esca_core.storage.redis_client import RedisClient
from esca_core.storage.mongo_client import MongoClient
from esca_core.storage.s3_client import S3Client
import asyncio
from broker_app.api.mgmt import run_data_purge
from broker_app.api.deps import engine

from broker_app.api.routes import router
from broker_app.api.ops import router as ops_router
from broker_app.api.tokens import router as tokens_router
from broker_app.api.mgmt import router as mgmt_router
from broker_app.api.users import router as users_router
from broker_app.api.oidc import oauth
from broker_app.api.auth import create_access_token
from esca_core.models import User, Project, ProjectMember, ProjectRole
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from starlette.requests import Request
from starlette.middleware.sessions import SessionMiddleware
from fastapi.responses import RedirectResponse
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = None
    if settings.REDIS_URL:
        app.state.redis = RedisClient(
            url=settings.REDIS_URL,
            ssl_ca_certs=settings.CA_CERT_PATH,
            username=settings.REDIS_USERNAME,
            password=settings.REDIS_PASSWORD,
            ssl=settings.REDIS_SSL,
            ssl_cert_reqs="none" if not settings.REDIS_VERIFY_SSL else None,
            key_prefix=settings.REDIS_KEY_PREFIX
        )
        
    app.state.mongo = None
    if settings.MONGO_URL:
        app.state.mongo = MongoClient(
            url=settings.MONGO_URL,
            tls_ca_file=settings.CA_CERT_PATH,
            tls_cert_key_file=settings.MONGO_TLS_CERT_KEY_FILE,
            native_json=settings.MONGO_NATIVE_JSON,
        )
        
    app.state.s3 = None
    if settings.S3_ENDPOINT_URL:
        app.state.s3 = S3Client(
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            ca_cert_path=settings.CA_CERT_PATH,
            verify_ssl=settings.S3_VERIFY_SSL
        )
        await app.state.s3.ensure_bucket()
    
    # Start background cleanup task
    async def cleanup_loop():
        while True:
            try:
                from sqlalchemy.ext.asyncio import AsyncSession
                async with AsyncSession(engine, expire_on_commit=False) as session:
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
        
    if app.state.redis:
        await app.state.redis.close()
    if app.state.mongo:
        app.state.mongo.close()
    # TODO: why not close s3 as well?

app = FastAPI(
    title="Esca Broker API", 
    lifespan=lifespan,
    servers=[{"url": "/api", "description": "Esca Gateway"}]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_middleware(SessionMiddleware, secret_key=settings.JWT_SECRET)
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

# Before the storage router, whose /{esca_id} routes would otherwise shadow /tokens.
app.include_router(tokens_router, prefix="/storage")
app.include_router(router, prefix="/storage")
app.include_router(ops_router, prefix="/storage")
app.include_router(mgmt_router, prefix="/mgmt")
app.include_router(users_router, prefix="/users")

@app.get("/auth/config")
async def get_auth_config():
    methods = []
    if settings.google_configured:
        methods.append({
            "id": "google",
            "name": "Google",
            "icon": "https://www.google.com/favicon.ico"
        })
    if settings.keycloak_configured:
        methods.append({
            "id": "keycloak",
            "name": "Keycloak",
            "icon": "keycloak" # Special case for frontend to use a Lucide icon
        })
    return {"methods": methods}

@app.get("/login/{provider}")
async def login(provider: str, request: Request):
    client = oauth.create_client(provider)
    if not client:
        raise HTTPException(status_code=400, detail=f"OAuth provider '{provider}' is not enabled or configured.")
    
    # Use FRONTEND_URL to ensure the redirect URI matches what's registered in the provider
    # and handles the /api proxy prefix correctly.
    # Allow explicit override via SSO_REDIRECT_URI
    if settings.SSO_REDIRECT_URI:
        redirect_uri = settings.SSO_REDIRECT_URI.replace("{provider}", provider)
    else:
        redirect_uri = f"{settings.FRONTEND_URL}/api/auth/callback/{provider}"
        
    return await client.authorize_redirect(request, redirect_uri)

@app.get("/auth/callback/{provider}")
async def auth_callback(provider: str, request: Request):
    client = oauth.create_client(provider)
    if not client:
        raise HTTPException(status_code=400, detail=f"OAuth provider '{provider}' is not enabled or configured.")
    
    # authorize_access_token will automatically use the redirect_uri stored in the session
    token = await client.authorize_access_token(request)
    user_info = token.get('userinfo')
    
    if not user_info:
        raise HTTPException(status_code=400, detail="Failed to get user info")
    
    email = user_info.get('email')
    sso_id = user_info.get('sub')
    full_name = user_info.get('name')
    
    async with AsyncSession(engine, expire_on_commit=False) as session:
        # Find or create user
        stmt = select(User).where(User.sso_id == sso_id, User.provider == provider)
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            # Check if this is the first user, if so make them admin
            stmt_count = select(sa.func.count()).select_from(User)
            count_result = await session.execute(stmt_count)
            count = count_result.scalar()
            
            user = User(
                email=email,
                sso_id=sso_id,
                provider=provider,
                full_name=full_name,
                is_admin=(count == 0)
            )
            session.add(user)
            await session.flush()
            
            # Create a default project for the new user
            project = Project(
                name=f"{email}'s Default Project",
                quota_bytes=1073741824  # 1GB default
            )
            session.add(project)
            await session.flush()
            
            # Add user as manager of their project
            pm = ProjectMember(project_id=project.id, user_id=user.id, role=ProjectRole.MANAGER)
            session.add(pm)
            await session.commit()
        
        # Create JWT token
        access_token = create_access_token(data={"sub": str(user.id)})
        
        
        response = RedirectResponse(url=f"{settings.FRONTEND_URL}/login/callback?token={access_token}")
        return response

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
