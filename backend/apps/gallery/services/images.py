"""Validasi & normalisasi unggahan gambar.

Keamanan: tipe ditentukan dari ISI berkas (Pillow), bukan ekstensi/Content-Type klien. Gambar di-decode lalu
di-encode ulang ke WEBP (membuang EXIF/GPS, payload tersembunyi, dan polyglot). Nama berkas dibuat server (UUID).
"""
from __future__ import annotations

import io
import uuid

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from .storage import get_storage

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000
MAX_SIDE = 2400
MIN_SIDE = 400


class ImageRejected(ValueError):
    pass


def process_upload(upload) -> bytes:
    max_bytes = settings.IMAGE_MAX_UPLOAD_BYTES
    if upload.size > max_bytes:
        raise ImageRejected(f"Ukuran berkas maksimal {max_bytes // (1024 * 1024)} MB.")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        upload.seek(0)
        probe = Image.open(upload)
        probe.verify()  # verify() membuat objek tak bisa dipakai lagi -> buka ulang
        upload.seek(0)
        img = Image.open(upload)
        if img.format not in ALLOWED_FORMATS:
            raise ImageRejected("Format harus JPEG, PNG, atau WEBP.")
        if getattr(img, "is_animated", False):
            raise ImageRejected("Gambar animasi tidak didukung.")
        img = ImageOps.exif_transpose(img)
        if min(img.size) < MIN_SIDE:
            raise ImageRejected(f"Resolusi terlalu kecil (minimal {MIN_SIDE}px pada sisi terpendek).")
        img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="WEBP", quality=82, method=4)
        return out.getvalue()
    except ImageRejected:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise ImageRejected("Berkas bukan gambar yang valid.") from exc


def store_image(upload, prefix: str) -> tuple[str, str]:
    """Return (url, storage_key)."""
    data = process_upload(upload)
    key = f"{prefix.strip('/')}/{uuid.uuid4().hex}.webp"
    url = get_storage().save(key, data, "image/webp")
    return url, key


def remove_image(storage_key: str) -> None:
    get_storage().delete(storage_key)
