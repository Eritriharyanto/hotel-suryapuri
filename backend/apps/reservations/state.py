"""State machine reservasi. Satu-satunya sumber kebenaran transisi yang sah."""
from .models import ReservationStatus as S

TRANSITIONS = {
    S.WAITING_PAYMENT: {S.CONFIRMED, S.EXPIRED, S.CANCELLED},
    S.CONFIRMED: {S.CHECKED_IN, S.CANCELLED, S.NO_SHOW},
    S.CHECKED_IN: {S.CHECKED_OUT},
    S.EXPIRED: {S.CONFIRMED},  # hanya untuk pembayaran terlambat saat kamar masih bebas
    S.CANCELLED: set(),
    S.CHECKED_OUT: set(),
    S.NO_SHOW: set(),
}

# Status yang memblokir kamar (reservation_rooms.is_active = True).
BLOCKING = {S.WAITING_PAYMENT, S.CONFIRMED, S.CHECKED_IN}
