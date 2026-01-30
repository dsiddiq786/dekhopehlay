import aioboto3
from botocore.config import Config
from app.core.config import settings
from typing import Optional
import mimetypes
from datetime import datetime
import uuid


class S3Client:
    """S3-compatible storage client."""
    
    def __init__(self):
        self.session = aioboto3.Session()
        self.bucket_name = settings.S3_BUCKET_NAME
        self.config = Config(
            signature_version='s3v4',
            s3={'addressing_style': 'path'}
        )
    
    def _get_client_params(self):
        """Get S3 client parameters."""
        params = {
            "service_name": "s3",
            "aws_access_key_id": settings.S3_ACCESS_KEY,
            "aws_secret_access_key": settings.S3_SECRET_KEY,
            "config": self.config,
        }
        if settings.S3_ENDPOINT_URL:
            params["endpoint_url"] = settings.S3_ENDPOINT_URL
        if settings.S3_REGION:
            params["region_name"] = settings.S3_REGION
        return params
    
    def generate_key(self, owner_id: str, file_type: str, extension: str) -> str:
        """Generate a unique S3 key for a file."""
        timestamp = datetime.utcnow().strftime("%Y%m%d")
        unique_id = uuid.uuid4().hex[:8]
        return f"{owner_id}/{file_type}/{timestamp}_{unique_id}{extension}"
    
    async def generate_presigned_upload_url(
        self,
        key: str,
        content_type: str,
        expires_in: int = 3600
    ) -> str:
        """Generate a presigned URL for uploading a file.
        
        Returns a URL that works from the browser (uses localhost instead of minio hostname).
        """
        async with self.session.client(**self._get_client_params()) as s3:
            url = await s3.generate_presigned_url(
                'put_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': key,
                    'ContentType': content_type,
                },
                ExpiresIn=expires_in,
            )
            # Replace internal Docker hostname with localhost for browser access
            # minio:9000 -> localhost:9000
            if 'minio:9000' in url:
                url = url.replace('minio:9000', 'localhost:9000')
            return url
    
    async def generate_presigned_download_url(
        self,
        key: str,
        expires_in: int = 3600
    ) -> str:
        """Generate a presigned URL for downloading a file."""
        async with self.session.client(**self._get_client_params()) as s3:
            url = await s3.generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': key,
                },
                ExpiresIn=expires_in,
            )
            return url
    
    async def upload_file(
        self,
        key: str,
        data: bytes,
        content_type: str
    ):
        """Upload a file directly."""
        async with self.session.client(**self._get_client_params()) as s3:
            await s3.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
    
    async def download_file(self, key: str) -> bytes:
        """Download a file."""
        async with self.session.client(**self._get_client_params()) as s3:
            response = await s3.get_object(
                Bucket=self.bucket_name,
                Key=key,
            )
            return await response['Body'].read()
    
    async def delete_file(self, key: str):
        """Delete a file."""
        async with self.session.client(**self._get_client_params()) as s3:
            await s3.delete_object(
                Bucket=self.bucket_name,
                Key=key,
            )
    
    async def file_exists(self, key: str) -> bool:
        """Check if a file exists."""
        async with self.session.client(**self._get_client_params()) as s3:
            try:
                await s3.head_object(
                    Bucket=self.bucket_name,
                    Key=key,
                )
                return True
            except Exception:
                return False
    
    async def get_file_size(self, key: str) -> Optional[int]:
        """Get the size of a file in bytes."""
        async with self.session.client(**self._get_client_params()) as s3:
            try:
                response = await s3.head_object(
                    Bucket=self.bucket_name,
                    Key=key,
                )
                return response.get('ContentLength')
            except Exception:
                return None
    
    def get_public_url(self, key: str) -> str:
        """Get the public URL for a file."""
        if settings.S3_PUBLIC_URL:
            return f"{settings.S3_PUBLIC_URL}/{key}"
        if settings.S3_ENDPOINT_URL:
            return f"{settings.S3_ENDPOINT_URL}/{self.bucket_name}/{key}"
        return f"https://{self.bucket_name}.s3.{settings.S3_REGION}.amazonaws.com/{key}"


# Singleton instance
s3_client = S3Client()
