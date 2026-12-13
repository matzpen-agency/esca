from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional
import json
import jsonpatch
import asyncio

class MongoClient:
    """
    Tier-2 payloads. By default a payload is stored as its exact bytes, so what is read back
    is what was saved. native_json=True instead stores JSON as a native document, which the
    legacy /project, /slice, /aggregate and /patch routes need; it costs a parse on every save
    (about half the write time at 4 MB) and reads back re-serialized JSON, not the original bytes.
    Documents of either kind are read back.
    """

    def __init__(self, url: str, tls_ca_file: Optional[str] = None, tls_cert_key_file: Optional[str] = None, native_json: bool = False):
        self.native_json = native_json
        kwargs = {}
        if tls_ca_file:
            kwargs['tlsCAFile'] = tls_ca_file
            kwargs['tls'] = True
        if tls_cert_key_file:
            kwargs['tlsCertificateKeyFile'] = tls_cert_key_file
            kwargs['tls'] = True
            
        self._client = AsyncIOMotorClient(url, directConnection=True, **kwargs)
        # Use default esca database and tier2_payloads collection
        self._db = self._client.get_database("esca")
        self._collection = self._db.get_collection("tier2_payloads")

    async def get_payload(self, key: str) -> Optional[bytes]:
        doc = await self._collection.find_one({"_id": key})
        if not doc:
            return None
        if doc.get("type") == "json":
            return json.dumps(doc["content"]).encode("utf-8")
        return doc.get("data")

    async def set_payload(self, key: str, payload: bytes) -> None:
        if not self.native_json:
            # insert, not upsert: a key is written once, so a collision fails instead of overwriting.
            await self._collection.insert_one({"_id": key, "data": payload, "type": "binary"})
            return
        try:
            # Try to store as native JSON if valid
            data = json.loads(payload.decode("utf-8"))
            if isinstance(data, dict) or isinstance(data, list):
                await self._collection.update_one(
                    {"_id": key},
                    {"$set": {"content": data, "type": "json"}},
                    upsert=True
                )
                return
        except:
            pass
            
        # Fallback to binary storage
        await self._collection.update_one(
            {"_id": key},
            {"$set": {"data": payload, "type": "binary"}},
            upsert=True
        )

    async def exists(self, key: str) -> bool:
        return await self._collection.count_documents({"_id": key}, limit=1) > 0

    async def delete_payload(self, key: str) -> None:
        await self._collection.delete_one({"_id": key})

    async def project_fields(self, key: str, fields: list[str]) -> Optional[dict]:
        projection = {f"content.{field}": 1 for field in fields}
        doc = await self._collection.find_one({"_id": key}, projection)
        return doc.get("content") if doc else None

    async def patch_document(self, key: str, patch: dict) -> None:
        """Applies a MongoDB-style update ($set, $push, etc.) or a JSON Patch."""
        doc = await self._collection.find_one({"_id": key})
        if not doc or doc.get("type") != "json":
            return

        # Simple heuristic: if any key starts with $, treat as MongoDB update
        if any(k.startswith("$") for k in patch.keys()):
            # Prefix all paths in the update with 'content.'
            prefixed_patch = {}
            for op, val in patch.items():
                prefixed_patch[op] = {f"content.{k}": v for k, v in val.items()}
            await self._collection.update_one({"_id": key}, prefixed_patch)
        else:
            # Otherwise treat as JSON Patch (using jsonpatch)
            patched_content = jsonpatch.apply_patch(doc["content"], patch)
            await self._collection.update_one(
                {"_id": key},
                {"$set": {"content": patched_content}}
            )

    async def slice_array(self, key: str, field: str, start: int, end: int, filter_query: Optional[dict] = None) -> Optional[list]:
        content_field = f"content.{field}"
        projection = {content_field: {"$slice": [start, end - start]}}
        
        if filter_query:
             # Prefix filter fields with 'as' name in aggregation
             pipeline = [
                 {"$match": {"_id": key}},
                 {"$project": {
                     "content": {
                         field: {
                             "$filter": {
                                 "input": f"$content.{field}",
                                 "as": "item",
                                 "cond": filter_query
                             }
                         }
                     }
                 }},
                 {"$project": {"content": {field: {"$slice": [f"$content.{field}", start, end - start]}}}}
             ]
             cursor = self._collection.aggregate(pipeline)
             result = await cursor.to_list(length=1)
             return result[0]["content"].get(field) if result else None
        
        doc = await self._collection.find_one({"_id": key}, projection)
        return doc["content"].get(field) if doc and "content" in doc else None

    async def aggregate(self, pipeline: list[dict], key: Optional[str] = None) -> list[dict]:
        # Prefix pipeline stages to work on 'content' field if needed
        # This is tricky because aggregation pipelines are complex.
        # For simplicity, we'll just run it as is, but maybe the agent should know the structure.
        # But if the agent thinks the document is the root, we should wrap/unwrap.
        
        full_pipeline = []
        if key:
            full_pipeline.append({"$match": {"_id": key}})
        
        # We can try to work on the 'content' field by adding a $replaceRoot
        full_pipeline.append({"$replaceRoot": {"newRoot": "$content"}})
        full_pipeline.extend(pipeline)
        
        cursor = self._collection.aggregate(full_pipeline)
        return await cursor.to_list(length=None)

    async def ping(self) -> bool:
        await asyncio.wait_for(self._client.admin.command('ping'), timeout=2.0)
        return True

    def close(self):
        self._client.close()
