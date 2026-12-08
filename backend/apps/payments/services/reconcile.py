"""Rekonsiliasi: menutup celah webhook yang hilang dan pembayaran yang tidak pernah dipakai."""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.reservations.services.transitions import expire_if_stale

from .. import state
from ..gateways import get_gateway
from ..gateways.base import GatewayAuthError, GatewayError, GatewayNotFound, GatewayTransient
from ..models import Payment, PaymentStatus as PS
from . import apply

logger = logging.getLogger("payments.events")
FORCE_EXPIRE_AFTER = timedelta(minutes=10)


def fail_stuck_creations(now, older_than=timedelta(minutes=2)):
    count = 0
    for pid in Payment.objects.filter(status=PS.PENDING, snap_token="", created_at__lt=now - older_than).values_list("id", flat=True):
        with transaction.atomic():
            p = Payment.objects.select_for_update().get(pk=pid)
            if p.status == PS.PENDING and not p.snap_token:
                state.move(p, PS.FAILED, detail="creation_stuck")
                p.save()
                count += 1
    return count


def _expire_unused(payment_id, now):
    """Tidak ada transaksi di gateway & waktu bayar habis -> aman ditandai expired."""
    with transaction.atomic():
        p = Payment.objects.select_for_update().get(pk=payment_id)
        if p.status != PS.PENDING:
            return "skip"
        state.move(p, PS.EXPIRED, detail="expired_unused")
        p.save()
        expire_if_stale(p.reservation_id, now=now)
    return "expired_unused"


def reconcile_payment(payment_id, now=None):
    now = now or timezone.now()
    payment = Payment.objects.get(pk=payment_id)
    if payment.status != PS.PENDING:
        return "skip"
    gateway = get_gateway()
    try:
        gs = gateway.get_status(payment.payment_code)
    except GatewayNotFound:
        return _expire_unused(payment_id, now) if payment.expired_at <= now else "not_started"
    except (GatewayTransient, GatewayAuthError) as exc:
        logger.warning("reconcile_gateway_error payment=%s error=%s", payment_id, type(exc).__name__)
        return "gateway_error"
    result = apply.apply_gateway_status(payment_id, gs, source="reconcile", now=now)
    if gs.outcome.value == "pending" and payment.expired_at + FORCE_EXPIRE_AFTER <= now:
        try:
            gateway.expire(payment.payment_code)  # best effort; hasilnya datang lewat webhook/reconcile berikutnya
        except GatewayError:
            pass
    return result
