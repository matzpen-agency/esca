from esca_sdk import EscaClient
from compute_app.config import settings
from fastapi import Request

async def get_esca_client():
    client = EscaClient(api_key=settings.API_KEY, base_url=settings.BROKER_URL)
    try:
        yield client
    finally:
        await client.close()
