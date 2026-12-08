from rest_framework import status
from rest_framework.exceptions import APIException


class RoomsUnavailable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Kamar yang dipilih sudah tidak tersedia untuk tanggal tersebut."
    default_code = "rooms_unavailable"


class InvalidTransition(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Perubahan status reservasi tidak diizinkan."
    default_code = "invalid_transition"


class CancellationNotAllowed(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Reservasi ini tidak dapat dibatalkan."
    default_code = "cancellation_not_allowed"


class EmailNotVerified(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Verifikasi email Anda terlebih dahulu sebelum membuat reservasi."
    default_code = "email_not_verified"
