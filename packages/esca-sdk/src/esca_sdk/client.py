import httpx
from typing import Union

class EscaClient:
    def __init__(self, api_key: str, base_url: str = "http://localhost:8000"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"}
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
        
    async def close(self):
        await self.client.aclose()
