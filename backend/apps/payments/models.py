import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PAID = "paid", "Paid"
    FAILED = "failed", "Failed"
    EXPIRED = "expired", "Expired"
    REFUNDED = "refunded", "Refunded"


class Payment(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation = models.ForeignKey("reservations.Reservation", on_delete=models.PROTECT, related_name="payments")
    # Dipakai sebagai order_id ke gateway. Unik, baru untuk setiap percobaan bayar (order_id gateway hanya boleh dipakai sekali).
    payment_code = models.CharField(max_length=40, unique=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)  # snapshot dari reservations.total_price
    gateway = models.CharField(max_length=20)
    gateway_transaction_id = models.CharField(max_length=100, null=True, blank=True)
    payment_method = models.CharField(max_length=40, blank=True)  # payment_type dari gateway
    status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    status_detail = models.CharField(max_length=100, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    expired_at = models.DateTimeField()
    snap_token = models.CharField(max_length=255, blank=True)
    redirect_url = models.URLField(max_length=500, blank=True)
    refunded_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    # Waktu email konfirmasi + receipt PDF terkirim (null = belum). Menjaga agar email tidak terkirim ganda.
    receipt_emailed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payments"
        constraints = [
            # Hanya satu pembayaran pending aktif per reservasi.
            models.UniqueConstraint(
                fields=["reservation"], condition=Q(status="pending"), name="one_pending_payment_per_reservation"
            ),
            models.UniqueConstraint(
                fields=["gateway", "gateway_transaction_id"],
                condition=Q(gateway_transaction_id__isnull=False),
                name="uniq_gateway_transaction",
            ),
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_positive"),
            models.CheckConstraint(
                condition=Q(refunded_amount__gte=0) & Q(refunded_amount__lte=F("amount")), name="payment_refund_within_amount"
            ),
            models.CheckConstraint(condition=Q(status__in=PaymentStatus.values), name="payment_status_valid"),
        ]
        indexes = [
            models.Index(fields=["status", "expired_at"], name="pay_status_expiry_idx"),
            models.Index(fields=["reservation", "-created_at"], name="pay_resv_created_idx"),
        ]


class PaymentEvent(models.Model):
    """Log mentah notifikasi gateway yang SIGNATURE-nya valid. Dasar idempotensi webhook."""

    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.SET_NULL, related_name="events")
    order_id = models.CharField(max_length=64)
    event_hash = models.CharField(max_length=64, unique=True)
    payload = models.JSONField()
    gateway_status = models.CharField(max_length=30, blank=True)
    result = models.CharField(max_length=30, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "payment_events"
        indexes = [models.Index(fields=["order_id"], name="pay_event_order_idx")]


class RefundStatus(models.TextChoices):
    REQUESTED = "requested", "Requested"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    MANUAL_REQUIRED = "manual_required", "Manual required"


class RefundReason(models.TextChoices):
    CANCELLATION = "cancellation", "Cancellation"
    LATE_PAYMENT = "late_payment", "Late payment, room taken"
    PAID_AFTER_CANCEL = "paid_after_cancel", "Paid after cancellation"
    DUPLICATE_PAYMENT = "duplicate_payment", "Duplicate payment"
    ADMIN = "admin", "Admin"
    GATEWAY_DASHBOARD = "gateway_dashboard", "Refund from gateway dashboard"


AUTOMATIC_REFUND_REASONS = [
    RefundReason.CANCELLATION, RefundReason.LATE_PAYMENT, RefundReason.PAID_AFTER_CANCEL, RefundReason.DUPLICATE_PAYMENT,
]


class Refund(TimeStampedModel):
    reservation = models.ForeignKey("reservations.Reservation", on_delete=models.PROTECT, related_name="refunds")
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=RefundStatus.choices, default=RefundStatus.REQUESTED)
    reason = models.CharField(max_length=30, choices=RefundReason.choices)
    # Dikirim ke gateway sebagai refund_key: permintaan ulang dengan key sama tidak menggandakan refund.
    refund_key = models.CharField(max_length=64, unique=True)
    gateway_refund_id = models.CharField(max_length=100, blank=True)
    failure_detail = models.CharField(max_length=255, blank=True)
    note = models.CharField(max_length=200, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "refunds"
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="refund_amount_positive"),
            # Refund otomatis: maksimal satu per pembayaran (mencegah refund ganda saat event berulang).
            models.UniqueConstraint(
                fields=["payment"], condition=Q(reason__in=AUTOMATIC_REFUND_REASONS), name="one_automatic_refund_per_payment"
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="refund_status_idx")]
