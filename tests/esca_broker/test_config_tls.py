import pytest
from unittest.mock import patch, MagicMock
import ssl

def test_deps_ssl_context(monkeypatch):
    import broker_app.config
    monkeypatch.setattr(broker_app.config.settings, "CA_CERT_PATH", "/path/to/ca.pem")
    monkeypatch.setattr(broker_app.config.settings, "PG_TLS_CERT_FILE", "/path/to/cert.pem")
    monkeypatch.setattr(broker_app.config.settings, "PG_TLS_KEY_FILE", "/path/to/key.pem")
    monkeypatch.setattr(broker_app.config.settings, "POSTGRES_SSL_MODE", "verify-ca")
    
    with patch('sqlalchemy.ext.asyncio.create_async_engine') as mock_engine:
        with patch('ssl.create_default_context') as mock_ssl:
            mock_context = MagicMock()
            mock_ssl.return_value = mock_context
            
            import sys
            import importlib
            if 'broker_app.api.deps' in sys.modules:
                importlib.reload(sys.modules['broker_app.api.deps'])
                
            mock_ssl.assert_called_with(cafile="/path/to/ca.pem")
            mock_context.load_cert_chain.assert_called_with(
                certfile="/path/to/cert.pem",
                keyfile="/path/to/key.pem"
            )
            
            _, kwargs = mock_engine.call_args
            assert "connect_args" in kwargs
            assert kwargs["connect_args"]["ssl"] == mock_context

def test_oidc_keycloak_registration(monkeypatch):
    import broker_app.config
    monkeypatch.setattr(broker_app.config.settings, "ENABLE_KEYCLOAK", True)
    monkeypatch.setattr(broker_app.config.settings, "KEYCLOAK_URL", "http://keycloak.local")
    monkeypatch.setattr(broker_app.config.settings, "KEYCLOAK_CLIENT_ID", "test-client")
    monkeypatch.setattr(broker_app.config.settings, "KEYCLOAK_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(broker_app.config.settings, "CA_CERT_PATH", "/path/to/ca.pem")
    
    with patch('authlib.integrations.starlette_client.OAuth.register') as mock_register:
        import sys
        import importlib
        if 'broker_app.api.oidc' in sys.modules:
            importlib.reload(sys.modules['broker_app.api.oidc'])
            
        mock_register.assert_any_call(
            name='keycloak',
            client_id="test-client",
            client_secret="test-secret",
            server_metadata_url="http://keycloak.local/.well-known/openid-configuration",
            client_kwargs={
                'scope': 'openid email profile',
                'timeout': 30.0,
                'verify': "/path/to/ca.pem"
            }
        )
