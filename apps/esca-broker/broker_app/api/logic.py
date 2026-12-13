import logging

from fastapi import HTTPException
from esca_core.models import EscaPointer
from typing import Optional
import uuid

logger = logging.getLogger(__name__)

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


# A MongoDB document holds at most 16 MiB; larger payloads go to S3.
MONGO_MAX_PAYLOAD_BYTES = 15_000_000


async def payload_exists(pointer: EscaPointer, redis, mongo, s3) -> bool:
    """Whether the pointer's payload is still in its tier, without reading it."""
    try:
        if pointer.tier == "redis" and redis is not None:
            return await redis.exists(pointer.physical_location)
        if pointer.tier == "mongo" and mongo is not None:
            return await mongo.exists(pointer.physical_location)
        if pointer.tier == "s3" and s3 is not None:
            return await s3.exists(pointer.physical_location)
    except Exception:
        logger.exception("Could not check payload %s in %s", pointer.physical_location, pointer.tier)
    return False


async def store_payload_in_tier(key_path: str, payload: bytes, redis, mongo, s3) -> str:
    """Store a payload in the tier its size calls for; returns the tier name."""
    size_bytes = len(payload)
    if redis is not None and size_bytes < 1_000_000:
        await redis.set_payload(key_path, payload)
        return "redis"
    if mongo is not None and size_bytes <= MONGO_MAX_PAYLOAD_BYTES:
        await mongo.set_payload(key_path, payload)
        return "mongo"
    if s3 is not None:
        await s3.set_payload(key_path, payload)
        return "s3"
    raise HTTPException(status_code=500, detail="No storage tiers available for this payload size")


async def discard_payload(tier: str, key_path: str, redis, mongo, s3) -> None:
    """Best-effort removal of a stored payload (after a failed commit, or a delete)."""
    try:
        if tier == "redis" and redis is not None:
            await redis.delete_payload(key_path)
        elif tier == "mongo" and mongo is not None:
            await mongo.delete_payload(key_path)
        elif tier == "s3" and s3 is not None:
            await s3.delete_payload(key_path)
    except Exception:
        logger.exception("Could not remove payload %s from %s; the purge job will not find it (no pointer)", key_path, tier)


async def commit_or_discard(db, tier: str, key_path: str, redis, mongo, s3) -> None:
    """
    Commit a new pointer whose payload is already stored. The pointer is what makes data
    reachable, so a failed commit leaves no reference; the orphaned payload is removed.
    """
    try:
        await db.commit()
    except BaseException:
        await db.rollback()
        await discard_payload(tier, key_path, redis, mongo, s3)
        raise
