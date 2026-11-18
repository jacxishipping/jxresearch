"""Object storage abstraction supporting AWS S3 / MinIO and local filesystem fallback."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from research_engine.core.config import Settings, get_settings
from research_engine.core.security import compute_sha256


class ObjectStorage(ABC):
    """Abstract blob store for raw HTML, markdown, PDFs, code, and dataset exports."""

    @abstractmethod
    async def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Persist bytes under key and return the canonical URI."""

    @abstractmethod
    async def get_bytes(self, key: str) -> bytes:
        """Retrieve stored bytes by key."""

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check whether key exists in object storage."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete an object by key."""


class LocalObjectStorage(ObjectStorage):
    """Filesystem-backed object storage for local development and unit tests."""

    def __init__(self, base_path: str | Path) -> None:
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        clean = key.lstrip("/").replace("..", "")
        target = (self.base_path / clean).resolve()
        if not str(target).startswith(str(self.base_path)):
            raise ValueError(f"Invalid storage key traversal attempt: {key}")
        return target

    async def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(target.write_bytes, data)
        return f"local://{key.lstrip('/')}"

    async def get_bytes(self, key: str) -> bytes:
        target = self._resolve_key(key)
        if not target.exists():
            raise FileNotFoundError(f"Object not found: {key}")
        return await asyncio.to_thread(target.read_bytes)

    async def exists(self, key: str) -> bool:
        return self._resolve_key(key).exists()

    async def delete(self, key: str) -> None:
        target = self._resolve_key(key)
        if target.exists():
            await asyncio.to_thread(target.unlink)


class S3ObjectStorage(ObjectStorage):
    """AWS S3 / S3-compatible object storage backend."""

    def __init__(
        self,
        bucket: str,
        region: str = "us-east-2",
        endpoint_url: str | None = None,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
    ) -> None:
        self.bucket = bucket
        kwargs: dict = {"region_name": region}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if aws_access_key_id and aws_secret_access_key:
            kwargs["aws_access_key_id"] = aws_access_key_id
            kwargs["aws_secret_access_key"] = aws_secret_access_key
        self._client = boto3.client("s3", **kwargs)

    async def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        clean_key = key.lstrip("/")
        checksum = compute_sha256(data)
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self.bucket,
            Key=clean_key,
            Body=data,
            ContentType=content_type,
            Metadata={"sha256": checksum},
        )
        return f"s3://{self.bucket}/{clean_key}"

    async def get_bytes(self, key: str) -> bytes:
        clean_key = key.lstrip("/")
        response = await asyncio.to_thread(self._client.get_object, Bucket=self.bucket, Key=clean_key)
        return await asyncio.to_thread(response["Body"].read)

    async def exists(self, key: str) -> bool:
        clean_key = key.lstrip("/")
        try:
            await asyncio.to_thread(self._client.head_object, Bucket=self.bucket, Key=clean_key)
            return True
        except ClientError:
            return False

    async def delete(self, key: str) -> None:
        clean_key = key.lstrip("/")
        await asyncio.to_thread(self._client.delete_object, Bucket=self.bucket, Key=clean_key)


def build_storage(settings: Settings | None = None) -> ObjectStorage:
    """Create configured S3ObjectStorage when S3_BUCKET is set, otherwise LocalObjectStorage."""
    cfg = settings or get_settings()
    if cfg.s3_bucket and (cfg.s3_endpoint_url or cfg.app_env == "production" or cfg.aws_access_key_id):
        return S3ObjectStorage(
            bucket=cfg.s3_bucket,
            region=cfg.aws_region,
            endpoint_url=cfg.s3_endpoint_url or None,
            aws_access_key_id=cfg.aws_access_key_id or None,
            aws_secret_access_key=cfg.aws_secret_access_key or None,
        )
    return LocalObjectStorage(cfg.local_storage_path)
