"""S3-compatible private storage client with local PrivateFileStorage fallback."""

from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings
from app.utils.storage import PrivateFileStorage


class ObjectStorageService:
    """Stores and retrieves private customer documents and PDF reports."""

    def __init__(self, local_base_dir: Path | None = None) -> None:
        self.local = PrivateFileStorage(base_dir=local_base_dir)

    def _s3_client(self) -> Any | None:
        endpoint = settings.effective_s3_endpoint
        if not endpoint or not settings.S3_ACCESS_KEY or not settings.S3_SECRET_KEY:
            return None
        if settings.APP_ENV == "test":
            return None
        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
        )

    def save_bytes(self, storage_key: str, content: bytes, content_type: str = "application/octet-stream") -> str:
        """Persist bytes locally and mirror to S3/MinIO when reachable."""
        self.local.save_bytes(storage_key, content)
        client = self._s3_client()
        if client is not None:
            try:
                client.put_object(
                    Bucket=settings.S3_BUCKET_NAME,
                    Key=storage_key,
                    Body=content,
                    ContentType=content_type,
                )
            except (BotoCoreError, ClientError):
                # Local private storage remains authoritative when MinIO/S3 is offline
                pass
        return storage_key

    def read_bytes(self, storage_key: str) -> bytes:
        try:
            return self.local.read_bytes(storage_key)
        except FileNotFoundError:
            client = self._s3_client()
            if client is not None:
                try:
                    obj = client.get_object(Bucket=settings.S3_BUCKET_NAME, Key=storage_key)
                    return bytes(obj["Body"].read())
                except (BotoCoreError, ClientError):
                    pass
            raise


object_storage = ObjectStorageService()
