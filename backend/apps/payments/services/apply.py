"""Titik tunggal untuk mengubah Payment/Reservation berdasarkan status yang SUDAH diverifikasi dari gateway.
Dipakai webhook, endpoint refresh-status, dan job rekonsiliasi, sehingga aturannya identik di semua jalur."""
import logging

from django.db import transaction
from django.utils import timezone

from apps.notifications import events as notif
from apps.notifications.models import NotificationType
from apps.notifications.services import notify_admins
from apps.reservations.errors import InvalidTransition, RoomsUnavailable
from apps.reservations.models import Reservation, ReservationStatus as RS
from apps.reservations.services.transitions import expire_if_stale, transition

from .. import state
from ..gateways.base import Outcome
from ..models import Payment, PaymentStatus as PS, Refund, RefundReason, RefundStatus
from . import refunds

logger = logging.getLogger("payments.events")


def apply_gateway_status(payment_id, gs, *, source, now=None) -> str:
    """Terapkan status gateway ke payment. Idempoten. Mengembalikan kode hasil (lihat HANDLERS)."""
    now = now or timezone.now()
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)  # urutan kunci global: payment -> room -> reservation

        if gs.order_id and gs.order_id != payment.payment_code:
            return _mismatch(payment, "order_id gateway berbeda", source)
        if gs.amount is not None and gs.amount != payment.amount:
            return _mismatch(payment, f"amount gateway {gs.amount} != {payment.amount}", source)
        if payment.gateway_transaction_id and gs.transaction_id and payment.gateway_transaction_id != gs.transaction_id:
            return _mismatch(payment, "transaction_id berbeda", source)

        handler = HANDLERS[gs.outcome]
        result = handler(payment, gs, now)
        logger.info("payment_status_applied payment=%s source=%s gateway_status=%s result=%s",
                    payment.pk, source, gs.raw_status, result)
        return result


def _mismatch(payment, detail, source):
    logger.error("payment_mismatch payment=%s source=%s detail=%s", payment.pk, source, detail)
    notify_admins(
        NotificationType.ADMIN_ALERT, "Pembayaran tidak cocok",
        f"Status gateway untuk pembayaran {payment.payment_code} tidak cocok dengan data kami ({detail}). Status TIDAK diubah; mohon diperiksa.",
        {"payment_id": str(payment.pk)},
    )
    return "amount_mismatch"


def _record_identity(payment, gs):
    changed = []
    if gs.payment_type and payment.payment_method != gs.payment_type:
        payment.payment_method, changed = gs.payment_type, changed + ["payment_method"]
    if gs.transaction_id and not payment.gateway_transaction_id:
        payment.gateway_transaction_id, changed = gs.transaction_id, changed + ["gateway_transaction_id"]
    return changed


# ------------------------------------------------------------------ handlers
def _on_paid(payment, gs, now):
    if payment.status == PS.PAID:
        return "ignored_duplicate"
    if payment.status == PS.REFUNDED:
        return "ignored_out_of_order"
    _record_identity(payment, gs)
    was = payment.status
    state.move(payment, PS.PAID, detail="late_settlement" if was != PS.PENDING else "settled")
    payment.paid_at = now
    payment.save()
    reservation_result = _settle_reservation(payment, now)
    reservation = Reservation.objects.select_related("user").get(pk=payment.reservation_id)
    notif.payment_paid(reservation, payment)
    if reservation_result == "confirmed":
        # Email konfirmasi + receipt PDF: hanya untuk pembayaran yang benar-benar mengonfirmasi reservasi
        # (bukan yang berujung refund). Dikirim setelah commit; gagal kirim tidak membatalkan pembayaran.
        from ..tasks import send_receipt_email_task

        transaction.on_commit(lambda pid=str(payment.pk): send_receipt_email_task.delay(pid))
    logger.info("payment_paid payment=%s previous=%s reservation_result=%s", payment.pk, was, reservation_result)
    return "applied"


def _settle_reservation(payment, now):
    for _ in range(3):
        reservation = Reservation.objects.select_related("user").get(pk=payment.reservation_id)
        if reservation.status in (RS.WAITING_PAYMENT, RS.EXPIRED):
            late = reservation.status == RS.EXPIRED
            try:
                transition(reservation.pk, RS.CONFIRMED, reason="late_payment" if late else "payment_paid", now=now)
                return "confirmed"
            except RoomsUnavailable:
                _refund_and_alert(payment, RefundReason.LATE_PAYMENT, "Pembayaran terlambat, kamar sudah terisi")
                return "refund_late_payment"
            except InvalidTransition:
                continue  # status berubah di antara baca dan kunci; baca ulang
        if reservation.status in (RS.CONFIRMED, RS.CHECKED_IN, RS.CHECKED_OUT):
            _refund_and_alert(payment, RefundReason.DUPLICATE_PAYMENT, "Pembayaran ganda untuk reservasi yang sudah lunas")
            return "refund_duplicate"
        _refund_and_alert(payment, RefundReason.PAID_AFTER_CANCEL, "Pembayaran masuk setelah reservasi dibatalkan")
        return "refund_after_cancel"
    raise RuntimeError(f"status reservasi tidak stabil untuk payment {payment.pk}")


def _refund_and_alert(payment, reason, text):
    refund = refunds.create_refund(payment, payment.amount, reason)
    notify_admins(
        NotificationType.ADMIN_ALERT, "Refund otomatis dibuat",
        f"{text}. Pembayaran {payment.payment_code} (Rp{payment.amount:,.0f}) akan direfund otomatis (refund #{refund.pk}).",
        {"payment_id": str(payment.pk), "refund_id": refund.pk},
    )


def _on_failed(payment, gs, now):
    if payment.status != PS.PENDING:
        return "ignored_out_of_order"
    _record_identity(payment, gs)
    state.move(payment, PS.FAILED, detail=f"gateway_{gs.raw_status}")
    payment.save()
    reservation = Reservation.objects.select_related("user").get(pk=payment.reservation_id)
    notif.payment_failed(reservation, payment)
    return "applied"


def _on_expired(payment, gs, now):
    if payment.status != PS.PENDING:
        return "ignored_out_of_order"
    state.move(payment, PS.EXPIRED, detail="gateway_expired" if gs.raw_status == "expire" else "expired")
    payment.save()
    expire_if_stale(payment.reservation_id, now=now)  # no-op bila hold belum lewat
    return "applied"


def _on_pending(payment, gs, now):
    changed = _record_identity(payment, gs) if payment.status == PS.PENDING else []
    if changed:
        payment.save(update_fields=[*changed, "updated_at"])
        return "applied"
    return "ignored_noop"


def _on_refunded(payment, gs, now):
    if payment.status == PS.REFUNDED:
        return "ignored_duplicate"
    if payment.status != PS.PAID:
        return "ignored_out_of_order"
    open_refund = payment.refunds.filter(status__in=[RefundStatus.REQUESTED, RefundStatus.PROCESSING]).order_by("-id").first()
    if open_refund is None:
        # Refund dilakukan di luar sistem (dashboard gateway): catat agar pembukuan tetap sinkron.
        refund = Refund.objects.create(
            reservation=payment.reservation, payment=payment, amount=payment.amount - payment.refunded_amount,
            status=RefundStatus.COMPLETED, reason=RefundReason.GATEWAY_DASHBOARD, refund_key=refunds.new_refund_key(),
            completed_at=now, note="Tercatat dari notifikasi gateway",
        ) if payment.amount > payment.refunded_amount else None
        payment.refunded_amount = payment.amount
        state.move(payment, PS.REFUNDED, detail="refunded_at_gateway")
        payment.save()
        notify_admins(
            NotificationType.ADMIN_ALERT, "Refund dilakukan di gateway",
            f"Pembayaran {payment.payment_code} direfund penuh lewat dashboard gateway. Mohon cek status reservasi terkait.",
            {"payment_id": str(payment.pk)},
        )
        return "applied"
    return "ignored_noop"  # refund dari sistem kita sendiri diselesaikan oleh process_refund (respons API sinkron)


def _on_partial_refund(payment, gs, now):
    if not payment.refunds.exists():
        notify_admins(
            NotificationType.ADMIN_ALERT, "Partial refund di gateway",
            f"Pembayaran {payment.payment_code} mengalami partial refund di luar sistem. Mohon dicatat manual.",
            {"payment_id": str(payment.pk)},
        )
    return "ignored_noop"


def _on_chargeback(payment, gs, now):
    logger.error("payment_chargeback payment=%s", payment.pk)
    notify_admins(
        NotificationType.ADMIN_ALERT, "Chargeback pembayaran",
        f"Pembayaran {payment.payment_code} berstatus chargeback di gateway. Perlu penanganan manual.",
        {"payment_id": str(payment.pk)},
    )
    return "ignored_noop"


def _on_unknown(payment, gs, now):
    logger.error("payment_unknown_status payment=%s status=%s", payment.pk, gs.raw_status)
    return "ignored_noop"


HANDLERS = {
    Outcome.PAID: _on_paid,
    Outcome.PENDING: _on_pending,
    Outcome.CHALLENGE: _on_pending,  # ditahan fraud detection: belum dianggap lunas
    Outcome.FAILED: _on_failed,
    Outcome.EXPIRED: _on_expired,
    Outcome.REFUNDED: _on_refunded,
    Outcome.PARTIAL_REFUND: _on_partial_refund,
    Outcome.CHARGEBACK: _on_chargeback,
    Outcome.UNKNOWN: _on_unknown,
}
