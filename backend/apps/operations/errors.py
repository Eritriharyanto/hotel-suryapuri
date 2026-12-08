from rest_framework import status
from rest_framework.exceptions import APIException


class OperationError(APIException):
    """Aturan operasional hotel dilanggar. Kode spesifik agar frontend bisa menampilkan pesan yang tepat."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "operation_not_allowed"
    default_detail = "Operasi tidak dapat dilakukan."

    def __init__(self, code, message, *, http_status=None):
        super().__init__(detail=message, code=code)
        if http_status:
            self.status_code = http_status
