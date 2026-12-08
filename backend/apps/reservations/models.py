import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import IntegrityError, models, transaction
from django.db.models import F, Q

from apps.core.models import TimeStampedModel

# --------------------------------------------------------------------------- konfigurasi bisnis


class HotelSettings(models.Model):
    """Singleton (pk=1). Semua angka bisnis yang bisa berubah ada di sini, bukan di kode."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("10.00"))
    service_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("10.00"))
    check_in_time = models.TimeField(default="14:00")
    check_out_time = models.TimeField(default="12:00")
    hold_minutes = models.PositiveSmallIntegerField(default=60)
    max_nights = models.PositiveSmallIntegerField(default=30)
    max_advance_days = models.PositiveSmallIntegerField(default=365)
    max_rooms_per_booking = models.PositiveSmallIntegerField(default=5)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hotel_settings"
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name="hotel_settings_singleton"),
            models.CheckConstraint(condition=Q(tax_rate__gte=0) & Q(tax_rate__lte=100), name="hotel_tax_range"),
            models.CheckConstraint(
                condition=Q(service_rate__gte=0) & Q(service_rate__lte=100), name="hotel_service_range"
            ),
        ]

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


DEFAULT_POLICY_RULES = [(168, "100.00"), (72, "50.00"), (0, "0.00")]  # >=7 hari 100%, >=3 hari 50%, sisanya 0%


class CancellationPolicy(TimeStampedModel):
    name = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False)
    # Pembatalan hanya diizinkan jika sisa jam menuju check-in >= nilai ini (0 = boleh sampai jam check-in).
    min_hours_to_cancel = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "cancellation_policies"
        verbose_name_plural = "cancellation policies"
        constraints = [
            models.UniqueConstraint(fields=["is_default"], condition=Q(is_default=True), name="one_default_policy")
        ]

    @classmethod
    def get_default(cls):
        policy = cls.objects.filter(is_default=True).first()
        if policy:
            return policy
        try:
            with transaction.atomic():
                policy = cls.objects.create(name="Kebijakan standar", is_default=True)
                CancellationPolicyRule.objects.bulk_create(
                    [CancellationPolicyRule(policy=policy, min_hours_before_checkin=h, refund_percent=p)
                     for h, p in DEFAULT_POLICY_RULES]
                )
            return policy
        except IntegrityError:  # dibuat bersamaan oleh proses lain
            return cls.objects.get(is_default=True)

    def snapshot(self):
        rules = self.rules.order_by("-min_hours_before_checkin")
        return {
            "policy_id": self.pk,
            "min_hours_to_cancel": self.min_hours_to_cancel,
            "rules": [
                {"min_hours": r.min_hours_before_checkin, "refund_percent": str(r.refund_percent)} for r in rules
            ],
        }


class CancellationPolicyRule(models.Model):
    policy = models.ForeignKey(CancellationPolicy, on_delete=models.CASCADE, related_name="rules")
    min_hours_before_checkin = models.PositiveIntegerField()
    refund_percent = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        db_table = "cancellation_policy_rules"
        constraints = [
            models.UniqueConstraint(fields=["policy", "min_hours_before_checkin"], name="uniq_policy_rule_hours"),
            models.CheckConstraint(
                condition=Q(refund_percent__gte=0) & Q(refund_percent__lte=100), name="rule_percent_range"
            ),
        ]


# --------------------------------------------------------------------------- reservasi


class ReservationStatus(models.TextChoices):
    WAITING_PAYMENT = "waiting_payment", "Waiting payment"
    CONFIRMED = "confirmed", "Confirmed"
    CHECKED_IN = "checked_in", "Checked in"
    CHECKED_OUT = "checked_out", "Checked out"
    CANCELLED = "cancelled", "Cancelled"
    EXPIRED = "expired", "Expired"
    NO_SHOW = "no_show", "No show"


class Reservation(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reservation_code = models.CharField(max_length=16, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    guest_name = models.CharField(max_length=150)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=20, blank=True, default="")
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    nights = models.PositiveSmallIntegerField()
    guest_count = models.PositiveSmallIntegerField()
    promotion = models.ForeignKey("promotions.Promotion", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=14, decimal_places=2)
    service_charge = models.DecimalField(max_digits=14, decimal_places=2)
    total_price = models.DecimalField(max_digits=14, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2)  # snapshot
    service_rate = models.DecimalField(max_digits=5, decimal_places=2)  # snapshot
    policy_snapshot = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=ReservationStatus.choices, default=ReservationStatus.WAITING_PAYMENT)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=64, null=True, blank=True)
    notes = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "reservations"
        constraints = [
            models.CheckConstraint(condition=Q(check_out_date__gt=F("check_in_date")), name="resv_dates_valid"),
            models.CheckConstraint(condition=Q(nights__gt=0), name="resv_nights_positive"),
            models.CheckConstraint(condition=Q(guest_count__gt=0), name="resv_guests_positive"),
            models.CheckConstraint(
                condition=Q(total_price=F("subtotal") - F("discount") + F("tax") + F("service_charge")),
                name="resv_total_consistent",
            ),
            models.CheckConstraint(condition=Q(status__in=ReservationStatus.values), name="resv_status_valid"),
            models.UniqueConstraint(fields=["user", "idempotency_key"], name="uniq_resv_idempotency"),
        ]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="resv_user_created_idx"),
            models.Index(fields=["status", "hold_expires_at"], name="resv_status_hold_idx"),
            models.Index(fields=["check_in_date"], name="resv_checkin_idx"),
            models.Index(fields=["check_out_date"], name="resv_checkout_idx"),
        ]


class ReservationRoom(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="reservation_rooms")
    room = models.ForeignKey("rooms.Room", on_delete=models.PROTECT, related_name="reservation_rooms")
    # [check_in, check_out): tanggal check-out bukan malam yang dihuni.
    stay_range = DateRangeField()
    # True selama status reservasi memblokir kamar (waiting_payment/confirmed/checked_in).
    is_active = models.BooleanField(default=True)
    guests = models.PositiveSmallIntegerField()
    price_per_night = models.DecimalField(max_digits=14, decimal_places=2)  # snapshot
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        db_table = "reservation_rooms"
        constraints = [
            # ANTI DOUBLE BOOKING: dua baris aktif untuk kamar yang sama tidak boleh tumpang tindih.
            ExclusionConstraint(
                name="no_overlapping_active_stays",
                expressions=[("room", RangeOperators.EQUAL), ("stay_range", RangeOperators.OVERLAPS)],
                condition=Q(is_active=True),
            ),
            models.CheckConstraint(condition=Q(stay_range__isempty=False), name="resv_room_range_not_empty"),
            models.CheckConstraint(condition=Q(guests__gt=0), name="resv_room_guests_positive"),
        ]
        indexes = [models.Index(fields=["reservation"], name="resv_room_resv_idx")]


class ReservationStatusHistory(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status = models.CharField(max_length=20)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reservation_status_history"
        ordering = ["id"]


class PromotionUsage(models.Model):
    promotion = models.ForeignKey("promotions.Promotion", on_delete=models.PROTECT, related_name="usages")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    reservation = models.OneToOneField(Reservation, on_delete=models.CASCADE, related_name="promotion_usage")
    released_at = models.DateTimeField(null=True, blank=True)  # diisi saat expired/cancelled (kuota kembali)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "promotion_usages"
        indexes = [models.Index(fields=["promotion", "user"], name="promo_usage_user_idx")]
