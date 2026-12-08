"""Task Celery pembayaran. Semua idempoten dan aman dijalankan paralel/berulang."""
import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .gateways import get_gateway
from .gateways.base import GatewayAuthError, GatewayError, GatewayTransient
from .models import Payment, PaymentStatus, Refund, RefundStatus
from .services import receipt_email, reconcile, refunds

logger = logging.getLogger("payments.events")
BATCH = 100


@shared_task(bind=True, max_retries=6)
def process_refund_task(self, refund_id):
    """Kirim refund ke gateway. Gangguan sementara diulang dengan jeda bertambah (refund_key sama = tidak ganda)."""
    try:
        return refunds.process_refund(refund_id)
    except (GatewayTransient, GatewayAuthError) as exc:
        if self.request.retries >= self.max_retries:
            logger.error("refund_retries_exhausted refund=%s error=%s", refund_id, type(exc).__name__)
            return refunds.mark_manual(refund_id, f"Gateway tidak dapat dihubungi ({type(exc).__name__}) setelah beberapa percobaan")
        raise self.retry(exc=exc, countdown=min(60 * 2 ** self.request.retries, 3600))


@shared_task
def expire_gateway_transaction_task(payment_id):
    """Matikan transaksi pending di gateway setelah reservasi dibatalkan (best effort)."""
    payment = Payment.objects.filter(pk=payment_id, status=PaymentStatus.PENDING).first()
    if payment is None:
        return "skip"
    try:
        get_gateway().expire(payment.payment_code)
    except GatewayError as exc:
        logger.warning("gateway_expire_failed payment=%s error=%s", payment_id, type(exc).__name__)
        return "failed"
    return "expired"


def _each(ids, fn):
    done = 0
    for pid in ids:
        try:
            fn(pid)
            done += 1
        except Exception:  # satu pembayaran bermasalah tidak boleh menghentikan batch
            logger.exception("payment_batch_item_failed payment=%s", pid)
    return done


@shared_task
def expire_stale_payments():
    """Tiap menit: pembayaran pending yang sudah lewat waktu dicek ke gateway, lalu di-expire bila memang tidak dipakai."""
    now = timezone.now()
    stuck = reconcile.fail_stuck_creations(now)
    ids = list(
        Payment.objects.filter(status=PaymentStatus.PENDING, expired_at__lt=now - timedelta(minutes=2))
        .order_by("expired_at").values_list("id", flat=True)[:BATCH]
    )
    return {"stuck_creations": stuck, "checked": _each(ids, lambda pid: reconcile.reconcile_payment(pid, now))}


@shared_task
def reconcile_pending_payments():
    """Tiap 5 menit: tangkap webhook yang hilang pada pembayaran pending yang sudah cukup lama."""
    now = timezone.now()
    ids = list(
        Payment.objects.filter(status=PaymentStatus.PENDING, created_at__lt=now - timedelta(minutes=10),
                               expired_at__gte=now - timedelta(minutes=2))
        .exclude(snap_token="").order_by("created_at").values_list("id", flat=True)[:BATCH]
    )
    return {"checked": _each(ids, lambda pid: reconcile.reconcile_payment(pid, now))}


@shared_task
def retry_stuck_refunds():
    """Tiap 10 menit: refund yang menggantung (proses terhenti) dikirim ulang dengan refund_key yang sama."""
    cutoff = timezone.now() - timedelta(minutes=15)
    ids = list(
        Refund.objects.filter(status__in=[RefundStatus.REQUESTED, RefundStatus.PROCESSING], updated_at__lt=cutoff)
        .values_list("id", flat=True)[:BATCH]
    )
    for rid in ids:
        process_refund_task.delay(rid)
    return len(ids)


@shared_task(bind=True, max_retries=5)
def send_receipt_email_task(self, payment_id, force=False):
    """Email konfirmasi + receipt PDF. Gangguan SMTP diulang dengan jeda bertambah; idempoten (lihat receipt_email)."""
    try:
        return receipt_email.send_receipt_email(payment_id, force=force)
    except Exception as exc:  # noqa: BLE001 - SMTP/jaringan; jangan log isi pesan (ada data tamu)
        if self.request.retries >= self.max_retries:
            logger.error("receipt_email_failed payment=%s error=%s", payment_id, type(exc).__name__)
            return "failed"
        raise self.retry(exc=exc, countdown=min(30 * 2 ** self.request.retries, 1800))
