from rest_framework import status
from rest_framework.exceptions import APIException


class PaymentNotAllowed(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Pembayaran tidak dapat dibuat untuk reservasi ini."
    default_code = "payment_not_allowed"


class PaymentInProgress(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Pembayaran sedang disiapkan, coba lagi sebentar."
    default_code = "payment_in_progress"


class GatewayUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "Layanan pembayaran sedang tidak dapat dihubungi. Silakan coba lagi."
    default_code = "gateway_unavailable"


class RefundNotAllowed(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Refund tidak dapat dibuat."
    default_code = "refund_not_allowed"
