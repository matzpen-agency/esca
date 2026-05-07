import pytest
from unittest.mock import patch, MagicMock
from esca_core.storage.mongo_client import MongoClient
from esca_core.storage.redis_client import RedisClient
from esca_core.storage.s3_client import S3Client

@patch('esca_core.storage.mongo_client.AsyncIOMotorClient')
def test_mongo_client_tls_args(mock_motor):
    url = "mongodb://user:pass@localhost:27017"
    
    # Test without TLS
    MongoClient(url)
    mock_motor.assert_called_with(url, directConnection=True)
    
    # Test with custom CA
    MongoClient(url, tls_ca_file="/path/to/ca.pem")
    mock_motor.assert_called_with(url, tlsCAFile="/path/to/ca.pem", tls=True, directConnection=True)
    
    # Test with Mutual TLS
    MongoClient(url, tls_ca_file="/path/to/ca.pem", tls_cert_key_file="/path/to/cert.pem")
    mock_motor.assert_called_with(url, tlsCAFile="/path/to/ca.pem", tlsCertificateKeyFile="/path/to/cert.pem", tls=True, directConnection=True)

@patch('esca_core.storage.redis_client.redis.ConnectionPool.from_url')
def test_redis_client_tls_args(mock_from_url):
    url = "rediss://user:pass@localhost:6379/0"
    
    # Test without TLS args
    RedisClient(url)
    mock_from_url.assert_called_with(url, max_connections=50)
    
    # Test with custom CA
    RedisClient(url, ssl_ca_certs="/path/to/ca.pem")
    mock_from_url.assert_called_with(url, max_connections=50, ssl_ca_certs="/path/to/ca.pem", ssl_cert_reqs="required")

@patch('esca_core.storage.s3_client.aiobotocore.session.get_session')
@patch('esca_core.storage.s3_client.os.environ', {})
def test_s3_client_tls_args(mock_get_session):
    mock_session = MagicMock()
    mock_get_session.return_value = mock_session
    
    # Test without custom CA
    client = S3Client("http://localhost", "user", "pass")
    client._get_client()
    mock_session.create_client.assert_called_with(
        "s3",
        endpoint_url="http://localhost",
        aws_access_key_id="user",
        aws_secret_access_key="pass",
        region_name="us-east-1"
    )
    
    # Test with custom CA
    client_with_ca = S3Client("https://localhost", "user", "pass", ca_cert_path="/path/to/ca.pem")
    client_with_ca._get_client()
    mock_session.create_client.assert_called_with(
        "s3",
        endpoint_url="https://localhost",
        aws_access_key_id="user",
        aws_secret_access_key="pass",
        region_name="us-east-1",
        verify="/path/to/ca.pem"
    )
