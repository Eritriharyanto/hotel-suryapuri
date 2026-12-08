"""Membuat pembayaran & sinkronisasi status. Urutan kunci global: payment -> room -> reservation."""
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.reservations.models import Reservation, ReservationStatus as RS

from .. import state
from ..errors import GatewayUnavailable, PaymentInProgress, PaymentNotAllowed
from ..gateways import get_gateway
from ..gateways.base import GatewayAuthError, GatewayNotFound, GatewayRejected, GatewayTransient
from ..models import Payment, PaymentStatus as PS
from . import apply

logger = logging.getLogger("payments.events")
STALE_CREATION_SECONDS = 120  # pembayaran tanpa token lebih tua dari ini dianggap gagal dibuat

NOT_ALLOWED_TEXT = {
    RS.CONFIRMED: "Reservasi ini sudah dibayar.",
    RS.CHECKED_IN: "Reservasi ini sudah dibayar.",
    RS.CHECKED_OUT: "Reservasi ini sudah selesai.",
    RS.CANCELLED: "Reservasi ini sudah dibatalkan.",
    RS.EXPIRED: "Batas waktu pembayaran reservasi ini sudah habis. Silakan buat reservasi baru.",
    RS.NO_SHOW: "Reservasi ini tidak dapat dibayar.",
}


def _new_code(reservation):
    while True:
        code = f"PAY-{reservation.reservation_code}-{secrets.token_hex(3).upper()}"  # <= 50 karakter, hanya A-Z 0-9 -
        if not Payment.objects.filter(payment_code=code).exists():
            return code


def create_payment(*, user, reservation_id, now=None):
    """Mengembalikan (payment, created). Memakai ulang pembayaran pending yang masih berlaku."""
    now = now or timezone.now()
    gateway = get_gateway()

    # Tahap 1 (transaksi singkat, TANPA panggilan jaringan): validasi + buat baris payment.
    with transaction.atomic():
        # Hanya create_payment yang membuat payment pending untuk reservasi ini; advisory lock ini menyerialkannya TANPA
        # menyentuh urutan kunci baris (payment -> room -> reservation) yang dipakai webhook/cancel. Kunci ini diambil
        # paling awal dan tidak pernah ditunggu oleh pemegang kunci lain, jadi tidak bisa membentuk siklus.
        with connection.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"create_payment:{reservation_id}"])
        pending = list(Payment.objects.select_for_update().filter(reservation_id=reservation_id, status=PS.PENDING).order_by("id"))
        reservation = Reservation.objects.select_for_update().filter(pk=reservation_id, user=user).first()
        if reservation is None:
            raise NotFound()  # bukan milik user -> 404, keberadaan data tidak bocor
        if reservation.status != RS.WAITING_PAYMENT:
            raise PaymentNotAllowed(NOT_ALLOWED_TEXT.get(reservation.status, "Reservasi ini tidak dapat dibayar."))
        hold = reservation.hold_expires_at
        if hold is None or (hold - now).total_seconds() < settings.PAYMENT_MIN_REMAINING_SECONDS:
            raise PaymentNotAllowed("Batas waktu pembayaran hampir atau sudah habis. Silakan buat reservasi baru.")

        for existing in pending:  # sudah terkunci di atas; tidak boleh mengunci payment lagi setelah reservasi
            if existing.snap_token and existing.expired_at > now:
                return existing, False
            if not existing.snap_token and (now - existing.created_at).total_seconds() < STALE_CREATION_SECONDS:
                raise PaymentInProgress()
            state.move(existing, PS.FAILED, detail="superseded")  # percobaan lama tanpa token: aman diganti
            existing.save()

        payment = Payment.objects.create(
            reservation=reservation, payment_code=_new_code(reservation), amount=reservation.total_price,
            gateway=gateway.name, expired_at=hold,
        )
        info = dict(
            customer_name=reservation.guest_name, customer_email=reservation.guest_email,
            customer_phone=reservation.guest_phone, description=f"Reservasi {reservation.reservation_code}",
        )
        code, amount, expires_at = payment.payment_code, payment.amount, hold

    # Tahap 2: minta token ke gateway (di luar transaksi agar tidak menahan kunci database).
    try:
        charge = gateway.create_transaction(order_id=code, amount=amount, expires_at=expires_at, now=timezone.now(), **info)
    except (GatewayTransient, GatewayAuthError, GatewayRejected) as exc:
        _fail_creation(payment.pk, type(exc).__name__)
        logger.error("payment_create_failed payment=%s error=%s", payment.pk, type(exc).__name__)
        raise GatewayUnavailable()

    # Tahap 3: simpan token (jika reservasi berubah selama menunggu gateway, batalkan percobaan ini).
    changed_to = None
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        current = Reservation.objects.only("status").get(pk=locked.reservation_id).status
        if current != RS.WAITING_PAYMENT:
            state.move(locked, PS.FAILED, detail="reservation_changed")
            locked.save()
            changed_to = current
        else:
            locked.snap_token, locked.redirect_url = charge.token, charge.redirect_url
            locked.save(update_fields=["snap_token", "redirect_url", "updated_at"])
    if changed_to is not None:  # dilempar SETELAH transaksi commit, supaya penandaan 'failed' tidak ikut rollback
        raise PaymentNotAllowed(NOT_ALLOWED_TEXT.get(changed_to, "Reservasi ini tidak dapat dibayar."))
    logger.info("payment_created payment=%s reservation=%s amount=%s", locked.pk, locked.reservation_id, locked.amount)
    return locked, True


def _fail_creation(payment_id, error_name):
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if payment.status == PS.PENDING and not payment.snap_token:
            state.move(payment, PS.FAILED, detail=f"create_error_{error_name}"[:100])
            payment.save()


def sync_payment(payment, *, now=None):
    """Ambil status TERBARU dari gateway (server ke server) lalu terapkan. Aman dipanggil berulang."""
    try:
        gs = get_gateway().get_status(payment.payment_code)
    except GatewayNotFound:
        return "not_started"  # pelanggan belum membuka halaman bayar: belum ada transaksi di gateway
    except (GatewayTransient, GatewayAuthError):
        raise GatewayUnavailable()
    return apply.apply_gateway_status(payment.pk, gs, source="sync", now=now)
