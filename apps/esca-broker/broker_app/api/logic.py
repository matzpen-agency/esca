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
