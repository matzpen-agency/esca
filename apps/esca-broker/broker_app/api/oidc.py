from authlib.integrations.starlette_client import OAuth
from broker_app.config import settings

oauth = OAuth()

if settings.keycloak_configured:
    print("Registering Keycloak SSO provider")
    oauth.register(
        name='keycloak',
        client_id=settings.KEYCLOAK_CLIENT_ID,
        client_secret=settings.KEYCLOAK_CLIENT_SECRET,
        server_metadata_url=f"{settings.KEYCLOAK_URL}/.well-known/openid-configuration",
        client_kwargs={
            'scope': 'openid email profile',
            'timeout': 30.0,
            'verify': settings.CA_CERT_PATH if settings.CA_CERT_PATH and settings.KEYCLOAK_VERIFY_SSL else settings.KEYCLOAK_VERIFY_SSL
        }
    )
else:
    print(f"Keycloak SSO provider NOT registered. Enabled: {settings.ENABLE_KEYCLOAK}, URL: {settings.KEYCLOAK_URL is not None}, ID: {settings.KEYCLOAK_CLIENT_ID is not None}")

if settings.google_configured:
    print("Registering Google SSO provider")
    oauth.register(
        name='google',
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        server_metadata_url=settings.GOOGLE_CONF_URL,
        client_kwargs={
            'scope': 'openid email profile',
        }
    )
else:
    print(f"Google SSO provider NOT registered. Enabled: {settings.ENABLE_GOOGLE}, ID: {settings.GOOGLE_CLIENT_ID is not None}")
