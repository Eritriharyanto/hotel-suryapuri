"""Abstraksi penyimpanan gambar. Pilih backend lewat settings.IMAGE_STORAGE_CLASS.

- LocalImageStorage : development (MEDIA_ROOT). TIDAK untuk production multi-instance.
- S3ImageStorage    : production (boto3). ASSUMPTION: bucket/CDN membuat objek terbaca publik lewat
                      IMAGE_PUBLIC_BASE_URL; integrasi ini belum diuji ke S3 sungguhan.
"""
from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.utils.module_loading import import_string


class StorageError(Exception):
    pass


class ImageStorage:
    def save(self, key: str, data: bytes, content_type: str) -> str:  # -> URL publik
        raise NotImplementedError

    def delete(self, key: str) -> None:
        raise NotImplementedError

    @staticmethod
    def public_url(key: str) -> str:
        return f"{settings.IMAGE_PUBLIC_BASE_URL.rstrip('/')}/{key}"


class LocalImageStorage(ImageStorage):
    def _path(self, key: str) -> Path:
        root = Path(settings.MEDIA_ROOT).resolve()
        path = (root / key).resolve()
        if root not in path.parents:  # cegah path traversal
            raise StorageError("Kunci penyimpanan tidak valid.")
        return path

    def save(self, key, data, content_type):
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return self.public_url(key)

    def delete(self, key):
        try:
            self._path(key).unlink(missing_ok=True)
        except OSError:
            pass


class S3ImageStorage(ImageStorage):
    def __init__(self):
        try:
            import boto3  # noqa: WPS433
        except ImportError as exc:  # pragma: no cover
            raise StorageError("boto3 belum terpasang (pip install boto3).") from exc
        self.bucket = settings.S3_BUCKET
        self.client = boto3.client("s3", region_name=settings.S3_REGION or None, endpoint_url=settings.S3_ENDPOINT_URL or None)

    def save(self, key, data, content_type):
        try:
            self.client.put_object(
                Bucket=self.bucket, Key=key, Body=data, ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )
        except Exception as exc:  # pragma: no cover
            raise StorageError("Gagal menyimpan gambar ke storage.") from exc
        return self.public_url(key)

    def delete(self, key):  # pragma: no cover
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception:
            pass


def get_storage() -> ImageStorage:
    return import_string(settings.IMAGE_STORAGE_CLASS)()
