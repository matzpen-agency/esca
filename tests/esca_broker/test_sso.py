import pytest
from unittest.mock import patch, MagicMock
import os
import uuid
from broker_app.config import Settings
from broker_app.main import app
from fastapi.testclient import TestClient

def test_keycloak_not_configured_by_default():
    settings = Settings()
    assert not settings.keycloak_configured

def test_keycloak_configured_when_all_vars_present():
    with patch.dict(os.environ, {
        "ENABLE_KEYCLOAK": "true",
        "KEYCLOAK_URL": "http://keycloak:8080",
        "KEYCLOAK_CLIENT_ID": "esca",
        "KEYCLOAK_CLIENT_SECRET": "secret"
    }):
        settings = Settings()
        assert settings.keycloak_configured

def test_keycloak_not_configured_when_missing_var():
    with patch.dict(os.environ, {
        "ENABLE_KEYCLOAK": "true",
        "KEYCLOAK_URL": "http://keycloak:8080",
        # Missing Client ID
        "KEYCLOAK_CLIENT_SECRET": "secret"
    }):
        settings = Settings()
        assert not settings.keycloak_configured

def test_google_configured_when_all_vars_present():
    with patch.dict(os.environ, {
        "ENABLE_GOOGLE": "true",
        "GOOGLE_CLIENT_ID": "google-id",
        "GOOGLE_CLIENT_SECRET": "google-secret"
    }):
        settings = Settings()
        assert settings.google_configured

def test_auth_config_discovery():
    client = TestClient(app)
    # We need to mock settings for the app
    with patch("broker_app.main.settings") as mock_settings:
        mock_settings.google_configured = True
        mock_settings.keycloak_configured = False
        
        response = client.get("/auth/config")
        assert response.status_code == 200
        data = response.json()
        assert len(data["methods"]) == 1
        assert data["methods"][0]["id"] == "google"

        mock_settings.google_configured = True
        mock_settings.keycloak_configured = True
        response = client.get("/auth/config")
        data = response.json()
        assert len(data["methods"]) == 2
        ids = [m["id"] for m in data["methods"]]
        assert "google" in ids
        assert "keycloak" in ids
