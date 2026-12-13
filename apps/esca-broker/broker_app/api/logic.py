from fastapi import HTTPException
from esca_core.models import EscaPointer
from typing import Optional
import uuid

async def get_payload_from_tier(
    pointer: EscaPointer, 
    redis, 
    mongo, 
    s3
) -> Optional[bytes]:
    """Centralized logic to fetch physical payload from the correct storage tier."""
    if pointer.tier == "redis" and redis:
        return await redis.get_payload(pointer.physical_location)
    elif pointer.tier == "mongo" and mongo:
        return await mongo.get_payload(pointer.physical_location)
    elif pointer.tier == "s3" and s3:
        return await s3.get_payload(pointer.physical_location)
    return None


async def store_payload_in_tier(key_path: str, payload: bytes, redis, mongo, s3) -> str:
    """Store a payload in the tier its size calls for; returns the tier name."""
    size_bytes = len(payload)
    if redis is not None and size_bytes < 1_000_000:
        await redis.set_payload(key_path, payload)
        return "redis"
    if mongo is not None and size_bytes <= 50_000_000:
        await mongo.set_payload(key_path, payload)
        return "mongo"
    if s3 is not None:
        await s3.set_payload(key_path, payload)
        return "s3"
    raise HTTPException(status_code=500, detail="No storage tiers available for this payload size")
