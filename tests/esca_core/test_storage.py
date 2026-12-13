import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from esca_core.storage.mongo_client import MongoClient
from esca_core.storage.redis_client import RedisClient
import json

@pytest.mark.asyncio
async def test_mongo_client_stores_exact_bytes_by_default():
    with patch("esca_core.storage.mongo_client.AsyncIOMotorClient") as mock_motor:
        mock_client = MagicMock()
        mock_motor.return_value = mock_client
        mock_collection = AsyncMock()
        mock_client.get_database.return_value.get_collection.return_value = mock_collection
        client = MongoClient("mongodb://test")

        # Formatting, key order and non-ASCII text survive only if the bytes are kept as they are.
        payload = '{"b": 1.10,  "a": "שלום"}'.encode()
        await client.set_payload("test-key", payload)
        mock_collection.insert_one.assert_called_once_with({"_id": "test-key", "data": payload, "type": "binary"})
        mock_collection.update_one.assert_not_called()

        mock_collection.find_one.return_value = {"_id": "test-key", "data": payload, "type": "binary"}
        assert await client.get_payload("test-key") == payload


@pytest.mark.asyncio
async def test_mongo_client_set_get_json():
    with patch("esca_core.storage.mongo_client.AsyncIOMotorClient") as mock_motor:
        mock_client = MagicMock()
        mock_motor.return_value = mock_client
        mock_collection = AsyncMock()
        mock_client.get_database.return_value.get_collection.return_value = mock_collection
        
        client = MongoClient("mongodb://test", native_json=True)
        mock_motor.assert_called_with("mongodb://test", directConnection=True)
        
        # Test set_payload with JSON
        data = {"name": "test"}
        payload = json.dumps(data).encode()
        await client.set_payload("test-key", payload)
        
        mock_collection.update_one.assert_called_once()
        args, kwargs = mock_collection.update_one.call_args
        assert args[0]["_id"] == "test-key"
        assert args[1]["$set"]["type"] == "json"
        
        # Test get_payload
        mock_collection.find_one.return_value = {"_id": "test-key", "type": "json", "content": data}
        result = await client.get_payload("test-key")
        assert json.loads(result.decode()) == data

@pytest.mark.asyncio
async def test_redis_client_set_get():
    import fakeredis.aioredis
    mock_redis = fakeredis.aioredis.FakeRedis()
    
    with patch("esca_core.storage.redis_client.redis.Redis", return_value=mock_redis):
        client = RedisClient("redis://test")
        
        payload = b"binary data"
        await client.set_payload("test-key", payload)
        
        result = await client.get_payload("test-key")
        assert result == payload
        
        await client.delete_payload("test-key")
        result = await client.get_payload("test-key")
        assert result is None

@pytest.mark.asyncio
async def test_mongo_client_patch_json():
    with patch("esca_core.storage.mongo_client.AsyncIOMotorClient") as mock_motor:
        mock_client = MagicMock()
        mock_motor.return_value = mock_client
        mock_collection = AsyncMock()
        mock_client.get_database.return_value.get_collection.return_value = mock_collection
        
        client = MongoClient("mongodb://test")
        mock_motor.assert_called_with("mongodb://test", directConnection=True)
        
        # Mock existing doc
        mock_collection.find_one.return_value = {
            "_id": "test-key", 
            "type": "json", 
            "content": {"a": 1}
        }
        
        # Patch with MongoDB style
        patch_data = {"$set": {"b": 2}}
        await client.patch_document("test-key", patch_data)
        
        mock_collection.update_one.assert_called_once()
        args, kwargs = mock_collection.update_one.call_args
        assert "$set" in args[1]
        assert "content.b" in args[1]["$set"]

@pytest.mark.asyncio
async def test_mongo_client_delete():
    with patch("esca_core.storage.mongo_client.AsyncIOMotorClient") as mock_motor:
        mock_client = MagicMock()
        mock_motor.return_value = mock_client
        mock_collection = AsyncMock()
        mock_client.get_database.return_value.get_collection.return_value = mock_collection
        
        client = MongoClient("mongodb://test")
        mock_motor.assert_called_with("mongodb://test", directConnection=True)
        await client.delete_payload("test-key")
        mock_collection.delete_one.assert_called_once_with({"_id": "test-key"})

@pytest.mark.asyncio
async def test_s3_client_basic():
    from esca_core.storage.s3_client import S3Client
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        # Mock __aenter__ and __aexit__ for 'async with self._get_client() as client'
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        
        client = S3Client("http://s3", "key", "secret")
        
        # Test set
        await client.set_payload("k", b"data")
        mock_client.put_object.assert_called_once()
        
        # Test get
        mock_body = AsyncMock()
        mock_body.read.return_value = b"data"
        mock_client.get_object.return_value = {"Body": mock_body}
        res = await client.get_payload("k")
        assert res == b"data"
        
        # Test ping
        mock_client.list_buckets.return_value = {}
        assert await client.ping() is True

@pytest.mark.asyncio
async def test_s3_client_ping_failure():
    from esca_core.storage.s3_client import S3Client
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        mock_client.list_buckets.side_effect = Exception("error")
        
        client = S3Client("http://s3", "key", "secret")
        with pytest.raises(Exception, match="error"):
            await client.ping()

@pytest.mark.asyncio
async def test_s3_client_get_not_found():
    from esca_core.storage.s3_client import S3Client
    import botocore.exceptions
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        
        # Mock NoSuchKey error
        error_response = {'Error': {'Code': 'NoSuchKey'}}
        mock_client.get_object.side_effect = botocore.exceptions.ClientError(error_response, "get_object")
        
        client = S3Client("http://s3", "key", "secret")
        res = await client.get_payload("missing")
        assert res is None

@pytest.mark.asyncio
async def test_mongo_client_advanced_ops():
    with patch("esca_core.storage.mongo_client.AsyncIOMotorClient") as mock_motor:
        mock_client = MagicMock()
        mock_motor.return_value = mock_client
        mock_collection = AsyncMock()
        mock_client.get_database.return_value.get_collection.return_value = mock_collection
        
        client = MongoClient("mongodb://test")
        mock_motor.assert_called_with("mongodb://test", directConnection=True)
        
        # Test project_fields
        mock_collection.find_one.return_value = {"content": {"a": 1}}
        res = await client.project_fields("key", ["a"])
        assert res == {"a": 1}
        
        # Test slice_array
        mock_collection.find_one.return_value = {"content": {"arr": [1, 2, 3]}}
        res = await client.slice_array("key", "arr", 0, 10)
        assert res == [1, 2, 3]
        
        # Test aggregate
        mock_cursor = AsyncMock()
        mock_cursor.to_list.return_value = [{"result": 1}]
        mock_collection.aggregate = MagicMock(return_value=mock_cursor)
        res = await client.aggregate([{"$match": {}}], key="key")
        assert res == [{"result": 1}]
        
        # Test ping success
        mock_client.admin.command = AsyncMock(return_value={"ok": 1})
        assert await client.ping() is True

@pytest.mark.asyncio
async def test_mongo_client_ping_failure():
    with patch("esca_core.storage.mongo_client.AsyncIOMotorClient") as mock_motor:
        mock_client = MagicMock()
        mock_motor.return_value = mock_client
        mock_client.admin.command.side_effect = Exception("error")
        client = MongoClient("mongodb://test")
        with pytest.raises(Exception, match="error"):
            await client.ping()

@pytest.mark.asyncio
async def test_s3_client_ensure_bucket():
    from esca_core.storage.s3_client import S3Client
    import botocore.exceptions
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        
        # Scenario 1: Bucket exists
        mock_client.head_bucket.return_value = {}
        client = S3Client("http://s3", "key", "secret")
        await client.ensure_bucket()
        mock_client.head_bucket.assert_called_with(Bucket="esca-tier3")
        
        # Scenario 2: Bucket doesn't exist (404)
        error_response = {'Error': {'Code': '404'}}
        mock_client.head_bucket.side_effect = botocore.exceptions.ClientError(error_response, "head_bucket")
        mock_client.create_bucket.return_value = {}
        await client.ensure_bucket()
        mock_client.create_bucket.assert_called_with(Bucket="esca-tier3")
        
        # Scenario 3: Other error
        error_response = {'Error': {'Code': '500'}}
        mock_client.head_bucket.side_effect = botocore.exceptions.ClientError(error_response, "head_bucket")
        with pytest.raises(botocore.exceptions.ClientError):
            await client.ensure_bucket()

@pytest.mark.asyncio
async def test_s3_client_generate_presigned_url():
    from esca_core.storage.s3_client import S3Client
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        mock_client.generate_presigned_url.return_value = "http://signed"
        
        client = S3Client("http://s3", "key", "secret")
        url = await client.generate_presigned_url("mykey")
        assert url == "http://signed"
        mock_client.generate_presigned_url.assert_called_with(
            'get_object',
            Params={'Bucket': 'esca-tier3', 'Key': 'mykey'},
            ExpiresIn=3600
        )

@pytest.mark.asyncio
async def test_s3_client_stream_payload():
    from esca_core.storage.s3_client import S3Client
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        
        # Mocking async for chunk in response['Body']
        mock_body = MagicMock()
        mock_body.__aiter__.return_value = [b"chunk1", b"chunk2"]
        mock_client.get_object.return_value = {"Body": mock_body}
        
        client = S3Client("http://s3", "key", "secret")
        chunks = []
        async for chunk in client.stream_payload("mykey"):
            chunks.append(chunk)
        
        assert chunks == [b"chunk1", b"chunk2"]

@pytest.mark.asyncio
async def test_s3_client_delete_payload():
    from esca_core.storage.s3_client import S3Client
    with patch("aiobotocore.session.get_session") as mock_session_get:
        mock_session = MagicMock()
        mock_session_get.return_value = mock_session
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_session.create_client.return_value = mock_client
        
        client = S3Client("http://s3", "key", "secret")
        await client.delete_payload("mykey")
        mock_client.delete_object.assert_called_with(Bucket="esca-tier3", Key="mykey")

@pytest.mark.asyncio
async def test_s3_client_query_sql():
    from esca_core.storage.s3_client import S3Client
    with patch("esca_core.storage.s3_client.duckdb") as mock_duck:
        mock_con = MagicMock()
        mock_duck.connect.return_value = mock_con
        mock_con.execute.return_value.fetchall.return_value = [("val1", "val2")]
        mock_con.description = [("col1",), ("col2",)]
        
        client = S3Client("http://s3", "key", "secret")
        
        # Test CSV
        res = await client.query_sql("data.csv", "SELECT * FROM data")
        assert res == [{"col1": "val1", "col2": "val2"}]
        
        # Test Parquet
        res = await client.query_sql("data.parquet", "SELECT * FROM data")
        assert res == [{"col1": "val1", "col2": "val2"}]

@pytest.mark.asyncio
async def test_s3_client_profile_columns():
    from esca_core.storage.s3_client import S3Client
    client = S3Client("http://s3", "key", "secret")
    with patch.object(S3Client, "query_sql", new_callable=AsyncMock) as mock_query:
        mock_query.return_value = [{"column_name": "id", "column_type": "INTEGER"}]
        res = await client.profile_columns("data.csv")
        assert res == [{"column_name": "id", "column_type": "INTEGER"}]
        mock_query.assert_called_with("data.csv", "DESCRIBE data")

@pytest.mark.asyncio
async def test_s3_client_regex_search():
    from esca_core.storage.s3_client import S3Client
    client = S3Client("http://s3", "key", "secret")
    
    async def mock_stream(key):
        yield b"line1\nmatch this\nline3"
        yield b"another match\nfinal line"
    
    with patch.object(S3Client, "stream_payload", side_effect=mock_stream):
        matches = await client.regex_search("k", "match")
        assert matches == ["match this", "another match"]

@pytest.mark.asyncio
async def test_s3_client_regex_search_truncation():
    from esca_core.storage.s3_client import S3Client
    client = S3Client("http://s3", "key", "secret")
    
    async def mock_stream(key):
        yield b"match\n" * 1005
    
    with patch.object(S3Client, "stream_payload", side_effect=mock_stream):
        matches = await client.regex_search("k", "match")
        assert len(matches) == 1001
        assert matches[-1] == "... [truncated]"


@pytest.mark.asyncio
async def test_redis_requests_never_close_the_shared_pool():
    # Regression: each request used to build a client that owned the pool and disconnected
    # it on exit, cutting off every other request in flight.
    import asyncio
    import fakeredis.aioredis

    client = RedisClient("redis://test")
    client._redis = fakeredis.aioredis.FakeRedis()
    with patch.object(client._pool, "disconnect", new_callable=AsyncMock) as disconnect:
        await asyncio.gather(*(client.set_payload(f"k{i}", b"v") for i in range(50)))
        assert await asyncio.gather(*(client.get_payload(f"k{i}") for i in range(50))) == [b"v"] * 50
        disconnect.assert_not_awaited()
        await client.close()
        disconnect.assert_awaited_once()
