"""State machine pembayaran. Perpindahan di luar tabel ini DITOLAK."""
from .models import PaymentStatus as P

TRANSITIONS = {
    P.PENDING: {P.PAID, P.FAILED, P.EXPIRED},
    # Pembayaran terlambat/terverifikasi: uang benar-benar masuk walau kita sudah menandai expired/failed lokal.
    P.EXPIRED: {P.PAID},
    P.FAILED: {P.PAID},
    P.PAID: {P.REFUNDED},
    P.REFUNDED: set(),
}


class InvalidPaymentTransition(Exception):
    pass


def move(payment, to_status, *, detail=""):
    """Ubah status in-memory setelah validasi. Pemanggil wajib menyimpan dan memegang row lock."""
    if to_status not in TRANSITIONS.get(payment.status, set()):
        raise InvalidPaymentTransition(f"{payment.status} -> {to_status}")
    payment.status = to_status
    if detail:
        payment.status_detail = detail[:100]
