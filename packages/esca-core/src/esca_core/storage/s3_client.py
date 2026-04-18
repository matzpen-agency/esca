import aiobotocore.session
from typing import AsyncGenerator, Optional
import botocore.exceptions

class S3Client:
    def __init__(self, endpoint_url: str, aws_access_key_id: str, aws_secret_access_key: str, region_name: str = "us-east-1", bucket: str = "esca-tier3"):
        self.endpoint_url = endpoint_url
        self.aws_access_key_id = aws_access_key_id
        self.aws_secret_access_key = aws_secret_access_key
        self.region_name = region_name
        self.bucket = bucket
        self.session = aiobotocore.session.get_session()
        self._client_context = self.session.create_client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            region_name=self.region_name,
        )

    async def ensure_bucket(self):
        """Creates the bucket if it does not exist."""
        async with self._client_context as client:
            try:
                await client.head_bucket(Bucket=self.bucket)
            except botocore.exceptions.ClientError as e:
                if e.response['Error']['Code'] == '404':
                    await client.create_bucket(Bucket=self.bucket)
                else:
                    raise

    async def generate_presigned_url(self, key: str, expiration: int = 3600) -> str:
        """Generates a presigned GET URL for downloading direct-to-compute."""
        async with self._client_context as client:
            return await client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket, 'Key': key},
                ExpiresIn=expiration
            )

    async def get_payload(self, key: str) -> Optional[bytes]:
        """Gets payload entirely into memory. Caution with large files!"""
        async with self._client_context as client:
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
        async with self._client_context as client:
            response = await client.get_object(Bucket=self.bucket, Key=key)
            async for chunk in response['Body']:
                yield chunk

    async def set_payload(self, key: str, payload: bytes) -> None:
        async with self._client_context as client:
            await client.put_object(Bucket=self.bucket, Key=key, Body=payload)

    async def delete_payload(self, key: str) -> None:
        async with self._client_context as client:
            await client.delete_object(Bucket=self.bucket, Key=key)
