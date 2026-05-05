from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    CA_CERT_PATH: Optional[str] = None

# Test with empty string
os.environ["CA_CERT_PATH"] = ""
s1 = Settings()
print(f"Empty string: '{s1.CA_CERT_PATH}' (bool: {bool(s1.CA_CERT_PATH)})")

# Test with None (unset)
if "CA_CERT_PATH" in os.environ: del os.environ["CA_CERT_PATH"]
s2 = Settings()
print(f"Unset: {s2.CA_CERT_PATH} (bool: {bool(s2.CA_CERT_PATH)})")
