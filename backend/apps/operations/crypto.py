"""Enkripsi tingkat-field untuk data identitas tamu (UU PDP). Kunci dari FIELD_ENCRYPTION_KEY.
Mendukung rotasi: beberapa kunci dipisah koma; kunci PERTAMA dipakai menulis, semuanya bisa membaca."""
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _fernet() -> MultiFernet:
    keys = [k.strip() for k in (settings.FIELD_ENCRYPTION_KEY or "").split(",") if k.strip()]
    if not keys:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY belum diisi (Fernet key; lihat .env.example).")
    try:
        return MultiFernet([Fernet(k.encode()) for k in keys])
    except ValueError as exc:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY bukan kunci Fernet yang valid.") from exc


def encrypt(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ImproperlyConfigured("Data terenkripsi tidak dapat dibuka dengan FIELD_ENCRYPTION_KEY saat ini.") from exc


def mask(last4: str) -> str:
    return f"{'*' * 8}{last4}" if last4 else ""
