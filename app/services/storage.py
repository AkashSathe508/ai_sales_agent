"""File storage abstraction supporting local disk and S3."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from app.config.settings import get_settings

BASE_DIR = Path(__file__).resolve().parents[2]
_SAFE_SEGMENT_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    raw = Path(filename.replace("\\", "/")).name.strip()
    if not raw or raw in {".", ".."}:
        raise ValueError("Invalid filename")
    cleaned = _SAFE_SEGMENT_RE.sub("_", raw)
    return cleaned[:200]


def slugify_folder(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return cleaned or "folder"


class StorageBackend(Protocol):
    def save_bytes(self, relative_key: str, content: bytes) -> str: ...
    def read_bytes(self, storage_path: str) -> bytes: ...
    def delete(self, storage_path: str) -> None: ...


class LocalStorageBackend:
    """Stores files under BASE_DIR / upload_dir with path-traversal protection."""

    def __init__(self, root_dir: Path | None = None) -> None:
        settings = get_settings()
        configured = Path(settings.app.upload_dir)
        self._root = (
            root_dir or (configured if configured.is_absolute() else BASE_DIR / configured)
        ).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, relative_key: str) -> Path:
        candidate = (self._root / relative_key).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise ValueError("Path traversal blocked")
        return candidate

    def save_bytes(self, relative_key: str, content: bytes) -> str:
        target = self._resolve_safe(relative_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return str(target)

    def read_bytes(self, storage_path: str) -> bytes:
        path = Path(storage_path).resolve()
        if self._root not in path.parents and path != self._root:
            # Also allow reading sample documents if referenced directly
            sample_root = (BASE_DIR / "data" / "sample_documents").resolve()
            if sample_root not in path.parents:
                raise ValueError("Unauthorized storage path")
        return path.read_bytes()

    def delete(self, storage_path: str) -> None:
        path = Path(storage_path).resolve()
        if self._root in path.parents and path.is_file():
            path.unlink()


class S3StorageBackend:
    """S3 storage backend via boto3."""

    def __init__(self, bucket: str) -> None:
        import boto3

        self._bucket = bucket
        self._client = boto3.client("s3")

    def save_bytes(self, relative_key: str, content: bytes) -> str:
        key = relative_key.replace("\\", "/").lstrip("/")
        self._client.put_object(Bucket=self._bucket, Key=key, Body=content)
        return f"s3://{self._bucket}/{key}"

    def read_bytes(self, storage_path: str) -> bytes:
        key = storage_path.removeprefix(f"s3://{self._bucket}/")
        obj = self._client.get_object(Bucket=self._bucket, Key=key)
        return obj["Body"].read()

    def delete(self, storage_path: str) -> None:
        key = storage_path.removeprefix(f"s3://{self._bucket}/")
        self._client.delete_object(Bucket=self._bucket, Key=key)


def get_storage_backend() -> StorageBackend:
    settings = get_settings()
    if settings.app.storage_backend == "s3" and settings.app.s3_bucket:
        return S3StorageBackend(settings.app.s3_bucket)
    return LocalStorageBackend()
