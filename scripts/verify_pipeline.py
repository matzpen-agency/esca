import httpx
import asyncio
import os
import secrets
import string
import sys

# Support running both on host and inside Docker
BROKER_URL = os.getenv("BROKER_URL", "http://localhost:7010")
COMPUTE_URL = os.getenv("COMPUTE_URL", "http://localhost:7011")

# If we're inside a container, localhost might be different
if os.path.exists("/.dockerenv"):
    # If we are in the compute container, BROKER_URL is already in env
    # but COMPUTE_URL would be localhost:7001 internally
    if "7011" in COMPUTE_URL:
        COMPUTE_URL = "http://localhost:7001"

async def create_project_and_key():
    async with httpx.AsyncClient() as client:
        # Create Project
        print("Creating test project...")
        proj_resp = await client.post(f"{BROKER_URL}/mgmt/projects", json={
            "name": f"Verification-{secrets.token_hex(4)}",
            "quota_bytes": 1024 * 1024 * 100 # 100MB for testing
        })
        proj_resp.raise_for_status()
        project = proj_resp.json()
        print(f"Created project: {project['id']}")

        # Create API Key
        print("Creating API key...")
        key_resp = await client.post(f"{BROKER_URL}/mgmt/keys", json={
            "project_id": project['id'],
            "label": "Verification Key"
        })
        key_resp.raise_for_status()
        api_key_data = key_resp.json()
        print(f"Created API Key: {api_key_data['raw_key']}")
        return api_key_data['raw_key']

async def run_test(api_key, name, size, code):
    print(f"\n{'='*20}")
    print(f"Testing {name}")
    print(f"Target Size: {size} bytes")
    print(f"{'='*20}")
    
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {api_key}"}, timeout=60.0) as client:
        # 1. Upload
        payload = b"X" * size
        print(f"Uploading payload...")
        try:
            save_resp = await client.post(f"{BROKER_URL}/esca/save", content=payload)
            save_resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            print(f"Upload failed: {e.response.text}")
            return
            
        data = save_resp.json()
        esca_id = data['esca_id']
        tier = data['tier']
        print(f"SUCCESS: Uploaded to {tier} tier.")
        print(f"Esca ID: {esca_id}")

        # 2. Execute Compute
        print("Triggering compute execution...")
        try:
            comp_resp = await client.post(f"{COMPUTE_URL}/compute/execute", json={
                "esca_id": esca_id,
                "code": code
            })
            comp_resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            print(f"Compute request failed: {e.response.text}")
            return
            
        result = comp_resp.json()
        
        if result.get("success"):
            print("COMPUTE SUCCESS!")
            print(f"Output from Sandbox:\n---\n{result.get('stdout')}\n---")
            if result.get("logs"):
                print(f"Logs: {result.get('logs')}")
            if "result_esca_id" in result:
                print(f"Result summary saved as new Esca ID: {result['result_esca_id']}")
        else:
            print("COMPUTE FAILED!")
            print(f"Error: {result.get('error')}")
            print(f"Stderr: {result.get('stderr')}")

async def main():
    print("Starting Esca Pipeline Verification Script")
    try:
        api_key = await create_project_and_key()
    except Exception as e:
        print(f"Failed to initialize project/key: {e}")
        return
    
    # This code will run inside the e2b sandbox
    # It uses the `get_data()` helper provided by the compute server
    code = """
import sys
try:
    data = get_data()
    print(f"Hello from the Sandbox!")
    print(f"Data received successfully.")
    print(f"Data Length: {len(data)} bytes")
    print(f"First 50 bytes: {data[:50]}")
    
    # Do some 'exploration'
    if len(data) > 0:
        char_counts = {}
        for char in data[:1000].decode('utf-8', errors='ignore'):
            char_counts[char] = char_counts.get(char, 0) + 1
        print(f"Character counts in first 1000 bytes: {char_counts}")
except Exception as e:
    print(f"Error in sandbox: {str(e)}")
    sys.exit(1)
"""

    # Tier 1: Redis (< 1MB)
    await run_test(api_key, "Tier 1 (Redis)", 500_000, code)
    
    # Tier 2: Mongo (1MB - 50MB)
    await run_test(api_key, "Tier 2 (Mongo)", 2_000_000, code)
    
    # Tier 3: S3 (> 50MB)
    # Note: 51MB might take a moment to upload/download
    await run_test(api_key, "Tier 3 (S3)", 51_000_000, code)

    print("\nVerification process completed.")

if __name__ == "__main__":
    asyncio.run(main())
