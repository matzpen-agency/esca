from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional

class MongoClient:
    def __init__(self, url: str):
        self._client = AsyncIOMotorClient(url)
        # Use default esca database and tier2_payloads collection
        self._db = self._client.get_database("esca")
        self._collection = self._db.get_collection("tier2_payloads")

    async def get_payload(self, key: str) -> Optional[bytes]:
        doc = await self._collection.find_one({"_id": key})
        if doc and "data" in doc:
            return doc["data"]
        return None

    async def set_payload(self, key: str, payload: bytes) -> None:
        # payload can be BSON binary if needed, motor handles bytes cleanly.
        await self._collection.update_one(
            {"_id": key},
            {"$set": {"data": payload}},
            upsert=True
        )

    async def delete_payload(self, key: str) -> None:
        await self._collection.delete_one({"_id": key})

    def close(self):
        self._client.close()
