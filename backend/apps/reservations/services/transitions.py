import logging

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications import events as notif
from apps.rooms.models import Room

from ..errors import InvalidTransition, RoomsUnavailable
from ..models import Reservation, ReservationRoom, ReservationStatus as S, ReservationStatusHistory
from ..state import BLOCKING, TRANSITIONS
from . import promo

logger = logging.getLogger("reservations.events")


def transition(reservation_id, to_status, *, actor=None, reason="", now=None):
    """SATU-SATUNYA jalan mengubah status reservasi. Dikunci, divalidasi, dan dicatat riwayatnya."""
    now = now or timezone.now()
    with transaction.atomic():
        current = Reservation.objects.only("status").get(pk=reservation_id).status
        if current == S.EXPIRED and to_status == S.CONFIRMED:
            # Urutan kunci sama dengan booking (kamar dulu, baru reservasi) -> tanpa deadlock.
            list(
                Room.objects.select_for_update()
                .filter(reservation_rooms__reservation_id=reservation_id)
                .order_by("id")
                .values_list("id", flat=True)
            )
        r = Reservation.objects.select_for_update().get(pk=reservation_id)
        from_status = r.status
        if to_status not in TRANSITIONS.get(from_status, set()):
            raise InvalidTransition(f"Status '{from_status}' tidak dapat diubah menjadi '{to_status}'.")

        r.status = to_status
        fields = ["status", "updated_at"]
        if from_status == S.WAITING_PAYMENT:
            r.hold_expires_at = None
            fields.append("hold_expires_at")
        if to_status == S.CANCELLED:
            r.cancelled_at, r.cancel_reason = now, reason[:200]
            fields += ["cancelled_at", "cancel_reason"]
        r.save(update_fields=fields)

        was_blocking, now_blocking = from_status in BLOCKING, to_status in BLOCKING
        if was_blocking != now_blocking:
            try:
                with transaction.atomic():
                    ReservationRoom.objects.filter(reservation=r).update(is_active=now_blocking)
            except IntegrityError:  # exclusion constraint: kamar sudah diambil orang lain
                raise RoomsUnavailable("Kamar sudah tidak tersedia, reservasi tidak dapat diaktifkan kembali.")

        ReservationStatusHistory.objects.create(
            reservation=r, from_status=from_status, to_status=to_status, actor=actor, reason=reason[:200]
        )
        notif.on_status_changed(r, from_status, to_status)
        if to_status in (S.EXPIRED, S.CANCELLED):
            promo.release(r, now=now)
        elif from_status == S.EXPIRED and to_status == S.CONFIRMED:
            if not promo.reclaim(r):
                logger.warning("promo_reclaim_over_quota reservation=%s", r.pk)
        logger.info("status_changed reservation=%s %s->%s actor=%s", r.pk, from_status, to_status, getattr(actor, "pk", "system"))
        return r


def expire_if_stale(reservation_id, *, now=None) -> bool:
    """Expire-kan reservasi waiting_payment yang hold-nya lewat. Aman dipanggil berulang/paralel."""
    now = now or timezone.now()
    with transaction.atomic():
        stale = (
            Reservation.objects.select_for_update()
            .filter(pk=reservation_id, status=S.WAITING_PAYMENT, hold_expires_at__lte=now)
            .exists()
        )
        if not stale:
            return False
        transition(reservation_id, S.EXPIRED, reason="hold_expired", now=now)
        return True
