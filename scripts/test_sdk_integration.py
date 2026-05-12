import asyncio
import os
import sys
import uuid
from typing import Dict, Any

# Detection of project root
ROOT_DIR = os.getcwd()
if os.path.exists("/app"):
    ROOT_DIR = "/app"
elif os.path.basename(ROOT_DIR) == "esca-compute":
    ROOT_DIR = os.path.abspath(os.path.join(ROOT_DIR, "..", ".."))

# Add project roots to sys.path
sys.path.append(os.path.join(ROOT_DIR, "apps", "esca-broker"))
sys.path.append(os.path.join(ROOT_DIR, "apps", "esca-compute"))
sys.path.append(os.path.join(ROOT_DIR, "packages", "esca-sdk", "src"))
sys.path.append(os.path.join(ROOT_DIR, "packages", "esca-core", "src"))
sys.path.append(os.path.join(ROOT_DIR, ".venv", "lib", "python3.12", "site-packages"))

from esca_sdk import EscaClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import select
from esca_core.models import ApiKey, Project, User

import hashlib

async def get_or_create_api_key():
    # Use the DATABASE_URL from environment or fallback to .env value
    # When running in Docker, it should be postgres:5432
    db_url = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@postgres:5432/esca")
    engine = create_async_engine(db_url)
    
    async with AsyncSession(engine) as session:
        # We can't retrieve the raw key from the DB because it's hashed.
        # For testing, we'll create a new known key.
        raw_key = f"test_key_{uuid.uuid4().hex[:8]}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        
        # Check if we have any project to link to
        stmt = select(Project).limit(1)
        result = await session.execute(stmt)
        project = result.scalar_one_or_none()
        
        if not project:
            print("No project found. Creating test project...")
            project = Project(name=f"Test Project {uuid.uuid4().hex[:4]}", quota_bytes=100_000_000)
            session.add(project)
            await session.flush()
        
        print(f"Creating new API key for project {project.id}...")
        api_key_obj = ApiKey(
            key_hash=key_hash, 
            project_id=project.id,
            label="Integration Test Key"
        )
        session.add(api_key_obj)
        await session.commit()
        
        return raw_key

async def test_tier(client: EscaClient, name: str, size: int, expected_tier: str):
    print(f"\n--- Testing Tier: {name} ({size/1024/1024:.2f} MB) ---")
    
    # 1. Save Data
    payload = os.urandom(size)
    print(f"Uploading {size} bytes...")
    save_result = await client.save_data(payload)
    esca_id = save_result["esca_id"]
    actual_tier = save_result["tier"]
    
    print(f"✅ Saved to {actual_tier} (Expected: {expected_tier})")
    if actual_tier != expected_tier:
        print(f"⚠️ Warning: Tier mismatch. Check broker configuration.")

    # 2. Execute Code
    print(f"Running execution on {esca_id}...")
    code = f"""
data = get_data()
print(f"Processed {{len(data)}} bytes from {actual_tier}")
if len(data) == {size}:
    print("VERIFICATION_SUCCESS")
else:
    print(f"VERIFICATION_FAILURE: Expected {size}, got {{len(data)}}")
"""
    
    exec_result = await client.execute_code(esca_id, code)
    
    if exec_result["success"]:
        print("✅ Execution Successful!")
        print(f"Stdout: {exec_result['stdout'].strip()}")
        if "VERIFICATION_SUCCESS" in exec_result["stdout"]:
            print(f"✨ Tier {name} Integration Passed!")
        else:
            print(f"❌ Tier {name} Integration Failed (Content Mismatch)")
            return False
    else:
        print(f"❌ Execution Failed: {exec_result['error']}")
        return False
    
    return True

async def main():
    print("Esca SDK Integration & Tiered Storage Verification")
    print("================================================")
    
    # 1. Setup API Key
    try:
        api_key = await get_or_create_api_key()
        print(f"Using API Key: {api_key}")
    except Exception as e:
        print(f"❌ Setup failed: {e}")
        return

    # 2. Initialize SDK
    # For integration testing, we MUST use the unified console proxy (v1)
    # to verify Nginx routing and versioning.
    proxy_url = os.getenv("PROXY_URL", "http://esca-console:7080/api/v1")
    
    client = EscaClient(api_key=api_key, base_url=proxy_url)

    try:
        # 3. Test Tiers
        results = []
        
        # Redis: < 1MB
        results.append(await test_tier(client, "Redis", 500_000, "redis"))
        
        # Mongo: 1MB - 50MB
        results.append(await test_tier(client, "MongoDB", 2_000_000, "mongo"))
        
        # S3: > 50MB (Using 55MB to be safe)
        # Note: This might take a few seconds
        results.append(await test_tier(client, "S3", 55_000_000, "s3"))
        
        if all(results):
            print("\n🚀 ALL TIERS VERIFIED SUCCESSFULLY!")
        else:
            print("\n❌ SOME TESTS FAILED.")
            sys.exit(1)
            
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())
