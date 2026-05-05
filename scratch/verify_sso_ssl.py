import os
import sys

# Add apps/esca-broker to sys.path
sys.path.append(os.path.abspath("apps/esca-broker"))

from broker_app.config import Settings
from broker_app.api.oidc import oauth

def test_config():
    # Test 1: CA_CERT_PATH set, VERIFY=True
    os.environ["CA_CERT_PATH"] = "/tmp/ca.crt"
    os.environ["KEYCLOAK_VERIFY_SSL"] = "true"
    s = Settings()
    verify = s.CA_CERT_PATH if s.CA_CERT_PATH and s.KEYCLOAK_VERIFY_SSL else s.KEYCLOAK_VERIFY_SSL
    print(f"Test 1 (CA path): {verify} (Expected: /tmp/ca.crt)")
    assert verify == "/tmp/ca.crt"

    # Test 2: CA_CERT_PATH None, VERIFY=True
    os.environ.pop("CA_CERT_PATH", None)
    os.environ["KEYCLOAK_VERIFY_SSL"] = "true"
    s = Settings()
    verify = s.CA_CERT_PATH if s.CA_CERT_PATH and s.KEYCLOAK_VERIFY_SSL else s.KEYCLOAK_VERIFY_SSL
    print(f"Test 2 (Default): {verify} (Expected: True)")
    assert verify is True

    # Test 3: VERIFY=False
    os.environ["KEYCLOAK_VERIFY_SSL"] = "false"
    s = Settings()
    verify = s.CA_CERT_PATH if s.CA_CERT_PATH and s.KEYCLOAK_VERIFY_SSL else s.KEYCLOAK_VERIFY_SSL
    print(f"Test 3 (Skip): {verify} (Expected: False)")
    assert verify is False

if __name__ == "__main__":
    try:
        test_config()
        print("Verification successful!")
    except Exception as e:
        print(f"Verification failed: {e}")
        sys.exit(1)
