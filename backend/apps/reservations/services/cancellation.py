from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from ..errors import CancellationNotAllowed
from ..models import HotelSettings, Reservation, ReservationStatus as S
from . import pricing
from .transitions import transition


@dataclass(frozen=True)
class CancellationDecision:
    allowed: bool
    reason: str
    hours_before_checkin: float
    refund_percent: Decimal
    refund_amount: Decimal


def _checkin_datetime(reservation, cfg):
    naive = datetime.combine(reservation.check_in_date, cfg.check_in_time)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def evaluate(reservation, *, now=None) -> CancellationDecision:
    """Aturan dibaca dari policy_snapshot reservasi (bukan policy terbaru) -> hak pelanggan stabil."""
    now = now or timezone.now()
    cfg = HotelSettings.get()
    hours = (_checkin_datetime(reservation, cfg) - now).total_seconds() / 3600
    zero = Decimal("0.00")

    if reservation.status not in (S.WAITING_PAYMENT, S.CONFIRMED):
        return CancellationDecision(False, "Status reservasi tidak dapat dibatalkan.", hours, zero, zero)
    policy = reservation.policy_snapshot or {}
    if hours < policy.get("min_hours_to_cancel", 0):
        return CancellationDecision(False, "Batas waktu pembatalan sudah lewat.", hours, zero, zero)

    percent = zero
    if reservation.status == S.CONFIRMED:  # hanya yang sudah dibayar yang bisa direfund
        for rule in sorted(policy.get("rules", []), key=lambda r: -r["min_hours"]):
            if hours >= rule["min_hours"]:
                percent = Decimal(rule["refund_percent"])
                break
    amount = pricing.money(reservation.total_price * percent / Decimal(100))
    return CancellationDecision(True, "", hours, percent, amount)


def cancel_reservation(reservation_id, *, actor, reason="", now=None):
    """Batalkan reservasi. Dalam SATU transaksi: ubah status, catat refund sesuai kebijakan (jika sudah dibayar),
    dan matikan transaksi pending di gateway setelah commit."""
    # Import lokal: modul payments mengimpor reservasi, bukan sebaliknya (hindari impor melingkar).
    from apps.payments.models import Payment, PaymentStatus, RefundReason
    from apps.payments.services import refunds
    from apps.payments.tasks import expire_gateway_transaction_task

    now = now or timezone.now()
    with transaction.atomic():
        # Urutan kunci global: payment -> room -> reservation (sama dengan webhook, sehingga tidak deadlock).
        payments = list(
            Payment.objects.select_for_update()
            .filter(reservation_id=reservation_id, status__in=[PaymentStatus.PENDING, PaymentStatus.PAID])
            .order_by("id")
        )
        reservation = Reservation.objects.get(pk=reservation_id)
        decision = evaluate(reservation, now=now)
        if not decision.allowed:
            raise CancellationNotAllowed(decision.reason)
        transition(reservation_id, S.CANCELLED, actor=actor, reason=reason or "cancelled_by_user", now=now)

        paid = next((p for p in payments if p.status == PaymentStatus.PAID), None)
        if decision.refund_amount > 0 and paid is not None:
            refunds.create_refund(paid, decision.refund_amount, RefundReason.CANCELLATION, actor=actor)
        for p in payments:
            if p.status == PaymentStatus.PENDING and p.snap_token:
                transaction.on_commit(lambda pid=p.pk: expire_gateway_transaction_task.delay(pid))
    return decision
