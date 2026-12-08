import logging
import secrets

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.notifications import events as notif
from apps.notifications.models import NotificationType
from apps.notifications.services import notify_admins

from .. import state
from ..errors import RefundNotAllowed
from ..gateways import get_gateway
from ..gateways.base import GatewayAuthError, GatewayNotFound, GatewayRejected, GatewayTransient, Outcome
from ..models import AUTOMATIC_REFUND_REASONS, Payment, PaymentStatus, Refund, RefundReason, RefundStatus

logger = logging.getLogger("payments.events")


def new_refund_key():
    return "RF-" + secrets.token_hex(12)


def create_refund(payment, amount, reason, *, actor=None, note=""):
    """Buat permintaan refund (idempoten untuk refund otomatis). Aman dipanggil di dalam transaksi lain."""
    from ..tasks import process_refund_task

    with transaction.atomic():
        locked = Payment.objects.select_for_update().select_related("reservation__user").get(pk=payment.pk)
        if reason in AUTOMATIC_REFUND_REASONS:
            existing = locked.refunds.filter(reason__in=AUTOMATIC_REFUND_REASONS).first()
            if existing:
                return existing
        if locked.status != PaymentStatus.PAID:
            raise RefundNotAllowed("Hanya pembayaran berstatus paid yang dapat direfund.")
        reserved = locked.refunds.exclude(status=RefundStatus.FAILED).aggregate(s=Sum("amount"))["s"] or 0
        if amount <= 0 or reserved + amount > locked.amount:
            raise RefundNotAllowed("Nominal refund melebihi sisa pembayaran yang dapat direfund.")
        refund = Refund.objects.create(
            reservation=locked.reservation, payment=locked, amount=amount, reason=reason,
            refund_key=new_refund_key(), created_by=actor, note=note[:200],
        )
        notif.refund_requested(locked.reservation, refund)
        transaction.on_commit(lambda: process_refund_task.delay(refund.pk))
        logger.info("refund_requested refund=%s payment=%s amount=%s reason=%s", refund.pk, locked.pk, amount, reason)
        return refund


def _to_manual(refund, detail):
    refund.status = RefundStatus.MANUAL_REQUIRED
    refund.failure_detail = detail[:255]
    refund.save(update_fields=["status", "failure_detail", "updated_at"])
    notif.refund_manual(refund.reservation, refund)
    notify_admins(
        NotificationType.ADMIN_ALERT, "Refund perlu diproses manual",
        f"Refund #{refund.pk} untuk reservasi {refund.reservation.reservation_code} senilai Rp{refund.amount:,.0f} perlu "
        f"ditransfer manual. Alasan: {detail[:120]}",
        {"refund_id": refund.pk, "reservation_id": str(refund.reservation_id)},
    )
    logger.warning("refund_manual_required refund=%s detail=%s", refund.pk, detail[:120])
    return RefundStatus.MANUAL_REQUIRED


def _apply_completion(refund, payment, gateway_ref):
    refund.status = RefundStatus.COMPLETED
    refund.gateway_refund_id = gateway_ref[:100]
    refund.completed_at = timezone.now()
    refund.failure_detail = ""
    refund.save(update_fields=["status", "gateway_refund_id", "completed_at", "failure_detail", "updated_at"])
    payment.refunded_amount += refund.amount
    if payment.refunded_amount >= payment.amount and payment.status == PaymentStatus.PAID:
        state.move(payment, PaymentStatus.REFUNDED, detail="fully_refunded")
    payment.save(update_fields=["refunded_amount", "status", "status_detail", "updated_at"])
    notif.refund_completed(refund.reservation, refund)
    logger.info("refund_completed refund=%s payment=%s", refund.pk, payment.pk)


def process_refund(refund_id):
    """Kirim refund ke gateway. GatewayTransient/GatewayAuthError dibiarkan naik agar task mengulang (refund_key sama)."""
    gateway = get_gateway()
    with transaction.atomic():
        refund = Refund.objects.select_for_update().select_related("payment", "reservation__user").get(pk=refund_id)
        if refund.status not in (RefundStatus.REQUESTED, RefundStatus.PROCESSING):
            return refund.status
        payment = refund.payment
        if payment.status != PaymentStatus.PAID:
            refund.status = RefundStatus.FAILED
            refund.failure_detail = f"Pembayaran berstatus {payment.status}"
            refund.save(update_fields=["status", "failure_detail", "updated_at"])
            return RefundStatus.FAILED
        if not gateway.supports_refund(payment.payment_method):
            return _to_manual(refund, f"Metode bayar '{payment.payment_method or '-'}' tidak mendukung refund lewat API gateway")
        refund.status = RefundStatus.PROCESSING
        refund.save(update_fields=["status", "updated_at"])
        order_id, amount, key = payment.payment_code, refund.amount, refund.refund_key
        description = f"Refund reservasi {refund.reservation.reservation_code}"

    try:
        result = gateway.refund(order_id=order_id, amount=amount, refund_key=key, reason=description)
    except (GatewayTransient, GatewayAuthError):
        raise
    except (GatewayRejected, GatewayNotFound) as exc:
        with transaction.atomic():
            refund = Refund.objects.select_for_update().select_related("reservation__user").get(pk=refund_id)
            if refund.status == RefundStatus.PROCESSING:
                return _to_manual(refund, f"Ditolak gateway: {exc}")
        return RefundStatus.MANUAL_REQUIRED

    if result.detail == "duplicate_refund_key":
        # Gateway menjawab "Duplicate refund ID" (406). Jangan langsung dianggap sukses: pastikan lewat status transaksi.
        try:
            gs = gateway.get_status(order_id)
        except GatewayNotFound:
            gs = None
        if gs is None or gs.outcome not in (Outcome.REFUNDED, Outcome.PARTIAL_REFUND):
            with transaction.atomic():
                refund = Refund.objects.select_for_update().select_related("reservation__user").get(pk=refund_id)
                if refund.status == RefundStatus.PROCESSING:
                    return _to_manual(refund, "Gateway melaporkan refund_key duplikat tetapi transaksi belum berstatus refund")
            return RefundStatus.MANUAL_REQUIRED

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=refund.payment_id)  # urutan kunci: payment lalu refund
        refund = Refund.objects.select_for_update().select_related("reservation__user").get(pk=refund_id)
        if refund.status == RefundStatus.COMPLETED:
            return refund.status
        _apply_completion(refund, payment, result.refund_id or result.detail)
    return RefundStatus.COMPLETED


def mark_manual(refund_id, detail):
    """Dipakai task saat percobaan ulang ke gateway habis: refund dialihkan ke proses manual."""
    with transaction.atomic():
        refund = Refund.objects.select_for_update().select_related("reservation__user").get(pk=refund_id)
        if refund.status in (RefundStatus.REQUESTED, RefundStatus.PROCESSING):
            return _to_manual(refund, detail)
        return refund.status


def complete_manually(refund_id, *, actor, reference):
    with transaction.atomic():
        refund = Refund.objects.get(pk=refund_id)
        payment = Payment.objects.select_for_update().get(pk=refund.payment_id)
        refund = Refund.objects.select_for_update().select_related("reservation__user").get(pk=refund_id)
        if refund.status not in (RefundStatus.MANUAL_REQUIRED, RefundStatus.FAILED):
            raise RefundNotAllowed("Hanya refund berstatus manual_required atau failed yang dapat ditandai selesai manual.")
        if payment.status != PaymentStatus.PAID:
            raise RefundNotAllowed("Pembayaran tidak berstatus paid.")
        _apply_completion(refund, payment, f"manual:{reference}")
        logger.info("refund_manual_completed refund=%s actor=%s", refund.pk, actor.pk)
        return refund


def retry(refund_id, *, actor):
    from ..tasks import process_refund_task

    with transaction.atomic():
        refund = Refund.objects.select_for_update().get(pk=refund_id)
        if refund.status not in (RefundStatus.FAILED, RefundStatus.MANUAL_REQUIRED):
            raise RefundNotAllowed("Hanya refund failed/manual_required yang dapat diulang.")
        refund.status = RefundStatus.REQUESTED
        refund.failure_detail = ""
        refund.save(update_fields=["status", "failure_detail", "updated_at"])
        transaction.on_commit(lambda: process_refund_task.delay(refund.pk))
        logger.info("refund_retry refund=%s actor=%s", refund.pk, actor.pk)
        return refund
