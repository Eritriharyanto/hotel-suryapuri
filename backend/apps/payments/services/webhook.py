"""Penerimaan notifikasi (webhook) gateway. Idempoten dan tidak mempercayai isi notifikasi:
signature hanya filter awal, KEBENARAN status diambil ulang dari gateway (Status API)."""
import hashlib
import logging
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications.models import NotificationType
from apps.notifications.services import notify_admins

from ..gateways import get_gateway
from ..gateways.base import GatewayAuthError, GatewayNotFound, GatewayTransient
from ..models import Payment, PaymentEvent
from . import apply

logger = logging.getLogger("payments.webhook")

HASH_FIELDS = ("order_id", "transaction_id", "transaction_status", "status_code", "gross_amount", "fraud_status", "transaction_time")
KEEP_FIELDS = HASH_FIELDS + ("payment_type", "status_message", "settlement_time", "currency")  # signature_key/data kartu TIDAK disimpan


def event_hash(payload):
    raw = "|".join(str(payload.get(k, "")) for k in HASH_FIELDS)
    return hashlib.sha256(raw.encode()).hexdigest()


def _decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _record(payload, order_id):
    digest = event_hash(payload)
    kept = {k: payload[k] for k in KEEP_FIELDS if k in payload and isinstance(payload[k], (str, int, float))}
    try:
        with transaction.atomic():
            return PaymentEvent.objects.create(order_id=order_id, event_hash=digest, payload=kept), True
    except IntegrityError:
        return PaymentEvent.objects.get(event_hash=digest), False


def _finish(event, payment, gateway_status, result, now):
    event.payment, event.gateway_status, event.result, event.processed_at = payment, gateway_status[:30], result[:30], now
    event.save(update_fields=["payment", "gateway_status", "result", "processed_at"])


def handle_notification(payload, *, now=None):
    """Mengembalikan (http_status, result). 2xx = Midtrans berhenti mengirim ulang; 503 = minta kirim ulang."""
    now = now or timezone.now()
    if not isinstance(payload, dict):
        return 400, "bad_payload"
    order_id = payload.get("order_id")
    if not isinstance(order_id, str) or not order_id or len(order_id) > 64:
        return 400, "bad_payload"

    gateway = get_gateway()
    if not gateway.verify_notification(payload):
        logger.warning("webhook_invalid_signature order_id=%s", order_id[:64])  # tidak ada event/dampak apa pun
        return 403, "invalid_signature"

    event, created = _record(payload, order_id)
    if not created and event.processed_at is not None:
        logger.info("webhook_duplicate order_id=%s", order_id)
        return 200, "ignored_duplicate"

    payment = Payment.objects.filter(payment_code=order_id).first()
    if payment is None:
        _finish(event, None, str(payload.get("transaction_status", "")), "unknown_order", now)
        logger.warning("webhook_unknown_order order_id=%s", order_id)
        return 200, "unknown_order"

    notified = _decimal(payload.get("gross_amount"))
    if notified is not None and notified != payment.amount:
        _finish(event, payment, str(payload.get("transaction_status", "")), "amount_mismatch", now)
        logger.error("webhook_amount_mismatch payment=%s", payment.pk)
        notify_admins(NotificationType.ADMIN_ALERT, "Jumlah notifikasi pembayaran tidak cocok",
                      f"Notifikasi untuk {payment.payment_code} berisi jumlah berbeda dari data kami. Status TIDAK diubah.",
                      {"payment_id": str(payment.pk)})
        return 200, "amount_mismatch"

    try:
        gs = gateway.get_status(order_id)  # sumber kebenaran
    except (GatewayTransient, GatewayAuthError, GatewayNotFound) as exc:
        logger.error("webhook_status_check_failed payment=%s error=%s", payment.pk, type(exc).__name__)
        return 503, "gateway_unavailable"  # event belum 'processed', jadi percobaan ulang akan diproses

    result = apply.apply_gateway_status(payment.pk, gs, source="webhook", now=now)
    _finish(event, payment, gs.raw_status, result, now)
    logger.info("webhook_processed payment=%s gateway_status=%s result=%s", payment.pk, gs.raw_status, result)
    return 200, result
