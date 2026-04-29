from authlib.integrations.starlette_client import OAuth
from broker_app.config import settings

oauth = OAuth()

if settings.ENABLE_KEYCLOAK:
    oauth.register(
        name='keycloak',
        client_id=settings.KEYCLOAK_CLIENT_ID,
        client_secret=settings.KEYCLOAK_CLIENT_SECRET,
        server_metadata_url=f"{settings.KEYCLOAK_URL}/.well-known/openid-configuration",
        client_kwargs={
            'scope': 'openid email profile',
            'timeout': 30.0,
        }
    )

if settings.ENABLE_GOOGLE:
    oauth.register(
        name='google',
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        server_metadata_url=settings.GOOGLE_CONF_URL,
        client_kwargs={
            'scope': 'openid email profile',
        }
    )
