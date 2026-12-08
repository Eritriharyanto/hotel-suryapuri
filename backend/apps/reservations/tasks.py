import logging

from celery import shared_task
from django.utils import timezone

from .models import Reservation, ReservationStatus
from .services.transitions import expire_if_stale

logger = logging.getLogger("reservations.events")


@shared_task
def expire_stale_holds(batch_size=200):
    """Dijalankan Celery Beat tiap menit. Idempoten; aman jika berjalan paralel."""
    now = timezone.now()
    ids = list(
        Reservation.objects.filter(status=ReservationStatus.WAITING_PAYMENT, hold_expires_at__lte=now)
        .order_by("hold_expires_at")
        .values_list("id", flat=True)[:batch_size]
    )
    expired = sum(1 for rid in ids if expire_if_stale(rid, now=now))
    if expired:
        logger.info("holds_expired count=%d", expired)
    return expired
