"""Format error seragam: {"code": ..., "message": ..., "details": ...}."""
import logging

from django.db import IntegrityError
from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    if isinstance(exc, ProtectedError):
        return Response(
            {
                "code": "protected",
                "message": "Data ini masih dipakai oleh data lain dan tidak dapat dihapus.",
                "details": None,
            },
            status=status.HTTP_409_CONFLICT,
        )

    if isinstance(exc, IntegrityError):
        logger.warning("integrity_error", exc_info=exc)
        return Response(
            {"code": "conflict", "message": "Data bertentangan dengan data yang sudah ada.", "details": None},
            status=status.HTTP_409_CONFLICT,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        # 500: biarkan Django/Sentry menangani; jangan bocorkan detail ke klien.
        logger.exception("Unhandled exception")
        return None

    data = response.data
    if isinstance(exc, ValidationError):
        code, message, details = "validation_error", "Data yang dikirim tidak valid.", data
    else:
        detail = data.get("detail") if isinstance(data, dict) else None
        code = getattr(detail, "code", None) or getattr(exc, "default_code", "error")
        message = str(detail) if detail is not None else "Terjadi kesalahan."
        details = None
    response.data = {"code": code, "message": message, "details": details}
    return response


class Unauthorized(APIException):
    """401 eksplisit untuk endpoint publik (tanpa header WWW-Authenticate DRF akan menjadi 403)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Autentikasi gagal."
    default_code = "not_authenticated"
