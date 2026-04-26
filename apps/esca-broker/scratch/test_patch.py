
import httpx
import asyncio
import json

async def check_patch():
    async with httpx.AsyncClient() as client:
        # 1. List projects to get an ID
        resp = await client.get("http://localhost:7010/mgmt/projects")
        if resp.status_code != 200:
            print(f"Failed to list projects: {resp.status_code} {resp.text}")
            return
        
        projects = resp.json()
        if not projects:
            print("No projects found to test with.")
            return
        
        project_id = projects[0]['id']
        print(f"Testing with project ID: {project_id}")
        
        # 2. Try to patch quota
        new_quota = 5 * (1024 ** 3) # 5GB
        payload = {"quota_bytes": new_quota}
        print(f"Sending PATCH with payload: {json.dumps(payload)}")
        
        patch_resp = await client.patch(
            f"http://localhost:7010/mgmt/projects/{project_id}",
            json=payload
        )
        
        print(f"PATCH Response Status: {patch_resp.status_code}")
        print(f"PATCH Response Body: {patch_resp.text}")

if __name__ == "__main__":
    asyncio.run(check_patch())
