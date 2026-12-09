"""Object storage abstraction for Cloudflare R2 / MinIO (S3) and local disk dev fallback."""

from __future__ import annotations

import asyncio
import hashlib
from abc import ABC, abstractmethod
from pathlib import Path

import boto3
from botocore.config import Config as BotoConfig

from smartresume.config import Settings, settings


class StorageBackend(ABC):
    @abstractmethod
    async def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Persist bytes under *key* and return the SHA-256 hex digest."""

    @abstractmethod
    async def get_bytes(self, key: str) -> bytes:
        """Read raw bytes stored under *key*."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete object at *key* if present."""

    @abstractmethod
    async def presigned_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        """Return a time-limited download URL (or local path URI in local dev)."""


class LocalDiskStorage(StorageBackend):
    """Zero-dependency local filesystem storage for tests and offline dev."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, key: str) -> Path:
        clean = key.lstrip("/")
        target = (self.base_dir / clean).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValueError(f"Invalid storage key path traversal: {key!r}")
        return target

    async def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        path = self._resolve_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)
        return hashlib.sha256(data).hexdigest()

    async def get_bytes(self, key: str) -> bytes:
        path = self._resolve_path(key)
        if not path.exists():
            raise FileNotFoundError(f"Storage object not found: {key}")
        return await asyncio.to_thread(path.read_bytes)

    async def delete(self, key: str) -> None:
        path = self._resolve_path(key)
        if path.exists():
            await asyncio.to_thread(path.unlink)

    async def presigned_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        path = self._resolve_path(key)
        return path.as_uri()


class S3Storage(StorageBackend):
    """S3-compatible storage targeting Cloudflare R2 in prod and MinIO in local dev."""

    def __init__(self, cfg: Settings) -> None:
        self.bucket = cfg.s3_bucket_name
        self._bucket_checked = False
        self._client = boto3.client(
            "s3",
            endpoint_url=cfg.s3_endpoint_url or None,
            aws_access_key_id=cfg.s3_access_key_id,
            aws_secret_access_key=cfg.s3_secret_access_key,
            region_name=cfg.s3_region,
            config=BotoConfig(signature_version="s3v4"),
        )

    def _ensure_bucket_sync(self) -> None:
        if self._bucket_checked:
            return
        from botocore.exceptions import ClientError

        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self.bucket)
        self._bucket_checked = True

    async def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        clean_key = key.lstrip("/")
        await asyncio.to_thread(self._ensure_bucket_sync)
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self.bucket,
            Key=clean_key,
            Body=data,
            ContentType=content_type,
        )
        return hashlib.sha256(data).hexdigest()

    async def get_bytes(self, key: str) -> bytes:
        from botocore.exceptions import ClientError

        clean_key = key.lstrip("/")

        def _read() -> bytes:
            try:
                resp = self._client.get_object(Bucket=self.bucket, Key=clean_key)
                return resp["Body"].read()
            except ClientError as exc:
                code = str((exc.response or {}).get("Error", {}).get("Code") or "")
                status_code = int((exc.response or {}).get("ResponseMetadata", {}).get("HTTPStatusCode") or 0)
                if code in {"NoSuchKey", "NoSuchBucket", "NotFound", "404"} or status_code == 404:
                    raise FileNotFoundError(f"Storage object not found in S3: {key}") from exc
                raise

        return await asyncio.to_thread(_read)

    async def delete(self, key: str) -> None:
        clean_key = key.lstrip("/")
        await asyncio.to_thread(self._client.delete_object, Bucket=self.bucket, Key=clean_key)

    async def presigned_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        clean_key = key.lstrip("/")
        return await asyncio.to_thread(
            self._client.generate_presigned_url,
            "get_object",
            Params={"Bucket": self.bucket, "Key": clean_key},
            ExpiresIn=expires_in_seconds,
        )


def build_storage(cfg: Settings | None = None) -> StorageBackend:
    active = cfg or settings
    if active.storage_backend == "s3":
        return S3Storage(active)
    return LocalDiskStorage(active.local_storage_dir)
