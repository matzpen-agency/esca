import httpx
from typing import Union

class EscaClient:
    def __init__(self, api_key: str, base_url: str = "http://localhost:8000", verify_ssl: bool = True):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            verify=verify_ssl
        )
        
    async def save_data(self, payload: bytes) -> dict:
        """Saves payload to Esca Broker, returning Esca ID and metadata."""
        response = await self.client.post("/esca/save", content=payload)
        response.raise_for_status()
        return response.json()
        
    async def load_head(self, esca_id: str) -> bytes:
        """Loads direct payload data from Esca Broker by Esca ID."""
        response = await self.client.get(f"/esca/{esca_id}")
        response.raise_for_status()
        return response.content
        
    async def query_sql(self, esca_id: str, sql: str) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/query", json={"sql": sql})
        response.raise_for_status()
        return response.json()

    async def profile_columns(self, esca_id: str) -> dict:
        response = await self.client.get(f"/esca/{esca_id}/profile")
        response.raise_for_status()
        return response.json()

    async def regex_search(self, esca_id: str, pattern: str) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/search", json={"pattern": pattern})
        response.raise_for_status()
        return response.json()

    async def project_fields(self, esca_id: str, fields: list[str]) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/project", json={"fields": fields})
        response.raise_for_status()
        return response.json()

    async def patch_document(self, esca_id: str, patch: dict) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/patch", json={"patch": patch})
        response.raise_for_status()
        return response.json()

    async def slice_array(self, esca_id: str, field: str, start: int = 0, end: int = 10, filter_query: dict = None) -> dict:
        payload = {"field": field, "start": start, "end": end}
        if filter_query:
            payload["filter"] = filter_query
        response = await self.client.post(f"/esca/{esca_id}/slice", json=payload)
        response.raise_for_status()
        return response.json()

    async def aggregate(self, esca_id: str, pipeline: list[dict]) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/aggregate", json={"pipeline": pipeline})
        response.raise_for_status()
        return response.json()

    async def validate_schema(self, esca_id: str, schema: dict) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/validate", json={"schema": schema})
        response.raise_for_status()
        return response.json()

    async def to_markdown(self, esca_id: str, fields: list[str] = None) -> dict:
        payload = {}
        if fields:
            payload["fields"] = fields
        response = await self.client.post(f"/esca/{esca_id}/markdown", json=payload)
        response.raise_for_status()
        return response.json()

    async def diff_documents(self, esca_id: str, other_id: str) -> dict:
        response = await self.client.post(f"/esca/{esca_id}/diff", json={"other_id": other_id})
        response.raise_for_status()
        return response.json()

    async def copy_pointer(self, esca_id: str) -> dict:
        """Copies an existing pointer to the user's project to gain write access."""
        response = await self.client.post(f"/esca/{esca_id}/copy")
        response.raise_for_status()
        return response.json()

    async def close(self):
        await self.client.aclose()
