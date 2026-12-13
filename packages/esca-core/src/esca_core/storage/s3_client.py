import aiobotocore.session
from typing import AsyncGenerator, Optional
import botocore.exceptions
import duckdb
import os
import re
import asyncio

class S3Client:
    def __init__(self, endpoint_url: str, aws_access_key_id: str, aws_secret_access_key: str, region_name: str = "us-east-1", bucket: str = "esca-tier3", ca_cert_path: Optional[str] = None, verify_ssl: bool = True):
        self.endpoint_url = endpoint_url
        self.aws_access_key_id = aws_access_key_id
        self.aws_secret_access_key = aws_secret_access_key
        self.region_name = region_name
        self.bucket = bucket
        self.ca_cert_path = ca_cert_path
        self.verify_ssl = verify_ssl
        self.session = aiobotocore.session.get_session()

    def _get_client(self):
        kwargs = {}
        if not self.verify_ssl:
            kwargs['verify'] = False
        elif self.ca_cert_path:
            kwargs['verify'] = self.ca_cert_path
            
        return self.session.create_client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            region_name=self.region_name,
            **kwargs
        )

    async def ensure_bucket(self):
        """Creates the bucket if it does not exist."""
        async with self._get_client() as client:
            try:
                await client.head_bucket(Bucket=self.bucket)
            except botocore.exceptions.ClientError as e:
                if e.response['Error']['Code'] == '404':
                    await client.create_bucket(Bucket=self.bucket)
                else:
                    raise

    async def generate_presigned_url(self, key: str, expiration: int = 3600) -> str:
        """Generates a presigned GET URL for downloading direct-to-compute."""
        async with self._get_client() as client:
            return await client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket, 'Key': key},
                ExpiresIn=expiration
            )

    async def get_payload(self, key: str) -> Optional[bytes]:
        """Gets payload entirely into memory. Caution with large files!"""
        async with self._get_client() as client:
            try:
                response = await client.get_object(Bucket=self.bucket, Key=key)
                # Stream it fully to bytes
                return await response['Body'].read()
            except botocore.exceptions.ClientError as e:
                if e.response['Error']['Code'] == 'NoSuchKey':
                    return None
                raise

    async def stream_payload(self, key: str) -> AsyncGenerator[bytes, None]:
        """Returns an async generator to stream the payload in chunks."""
        async with self._get_client() as client:
            response = await client.get_object(Bucket=self.bucket, Key=key)
            async for chunk in response['Body']:
                yield chunk

    async def set_payload(self, key: str, payload: bytes) -> None:
        async with self._get_client() as client:
            await client.put_object(Bucket=self.bucket, Key=key, Body=payload)

    async def exists(self, key: str) -> bool:
        async with self._get_client() as client:
            try:
                await client.head_object(Bucket=self.bucket, Key=key)
                return True
            except botocore.exceptions.ClientError as e:
                if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                    return False
                raise

    async def delete_payload(self, key: str) -> None:
        async with self._get_client() as client:
            await client.delete_object(Bucket=self.bucket, Key=key)

    async def query_sql(self, key: str, sql: str) -> list[dict]:
        # DuckDB needs S3 credentials. Since we are using endpoint_url (MinIO), 
        # we need to configure it properly.
        if self.ca_cert_path:
            os.environ["SSL_CERT_FILE"] = self.ca_cert_path
            
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs;")
        con.execute(f"SET s3_endpoint='{self.endpoint_url.replace('http://', '').replace('https://', '')}';")
        con.execute(f"SET s3_access_key_id='{self.aws_access_key_id}';")
        con.execute(f"SET s3_secret_access_key='{self.aws_secret_access_key}';")
        if self.ca_cert_path:
            con.execute("SET s3_use_ssl=true;")
        else:
            con.execute("SET s3_use_ssl=false;") # For local MinIO usually
        con.execute("SET s3_url_style='path';")

        s3_path = f"s3://{self.bucket}/{key}"
        # We replace 'table' or similar in SQL if we want, but better to let user use the full path or provide a view
        # For simplicity, we'll create a view named 'data'
        try:
            if key.endswith(".parquet"):
                con.execute(f"CREATE VIEW data AS SELECT * FROM read_parquet('{s3_path}')")
            else:
                con.execute(f"CREATE VIEW data AS SELECT * FROM read_csv_auto('{s3_path}')")
            
            res = con.execute(sql).fetchall()
            cols = [desc[0] for desc in con.description]
            return [dict(zip(cols, row)) for row in res]
        finally:
            con.close()

    async def profile_columns(self, key: str) -> list[dict]:
        return await self.query_sql(key, "DESCRIBE data")

    async def regex_search(self, key: str, pattern: str) -> list[str]:
        regex = re.compile(pattern)
        matches = []
        async for chunk in self.stream_payload(key):
            lines = chunk.decode("utf-8", errors="ignore").splitlines()
            for line in lines:
                if regex.search(line):
                    if len(matches) >= 1000: # Limit result size
                        matches.append("... [truncated]")
                        return matches
                    matches.append(line)
        return matches

    async def ping(self) -> bool:
        async with self._get_client() as client:
            await asyncio.wait_for(client.list_buckets(), timeout=2.0)
        return True
