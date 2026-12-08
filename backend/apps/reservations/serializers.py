import re

from rest_framework import serializers

from apps.accounts.serializers import normalize_phone
from apps.payments.serializers import PaymentSummarySerializer, RefundSummarySerializer
from apps.rooms.serializers import RoomTypePublicSerializer

from .models import CancellationPolicy, CancellationPolicyRule, HotelSettings, Reservation, ReservationRoom

IDEMPOTENCY_RE = re.compile(r"^[A-Za-z0-9_\-]{8,64}$")


class AvailabilityQuerySerializer(serializers.Serializer):
    check_in_date = serializers.DateField()
    check_out_date = serializers.DateField()
    guests = serializers.IntegerField(min_value=1, max_value=50, default=1)


class ItemSerializer(serializers.Serializer):
    room_type = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=10)


class QuoteRequestSerializer(serializers.Serializer):
    # Field lain (mis. "total_price", "price") yang dikirim klien diabaikan: harga hanya dari backend.
    check_in_date = serializers.DateField()
    check_out_date = serializers.DateField()
    guest_count = serializers.IntegerField(min_value=1, max_value=50)
    items = ItemSerializer(many=True, allow_empty=False, max_length=10)
    promo_code = serializers.CharField(required=False, allow_blank=True, max_length=40)

    def to_services(self):
        d = self.validated_data
        return {
            "check_in": d["check_in_date"], "check_out": d["check_out_date"], "guest_count": d["guest_count"],
            "items": d["items"], "promo_code": d.get("promo_code") or None,
        }


class ReservationCreateSerializer(QuoteRequestSerializer):
    guest_name = serializers.CharField(required=False, max_length=150)
    guest_email = serializers.EmailField(required=False)
    guest_phone = serializers.CharField(required=False, allow_blank=True, max_length=20)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate_guest_phone(self, value):
        return normalize_phone(value)

    def to_services(self):
        d = self.validated_data
        out = super().to_services()
        out.update({k: d[k] for k in ("guest_name", "guest_email", "guest_phone", "notes") if k in d})
        return out


class QuoteLineSerializer(serializers.Serializer):
    room_type = serializers.IntegerField(source="room_type.pk")
    room_type_name = serializers.CharField(source="room_type.name")
    quantity = serializers.IntegerField()
    price_per_night = serializers.DecimalField(max_digits=14, decimal_places=2)
    nights = serializers.IntegerField()
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)


class QuoteSerializer(serializers.Serializer):
    nights = serializers.IntegerField()
    lines = QuoteLineSerializer(many=True)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)
    discount = serializers.DecimalField(max_digits=14, decimal_places=2)
    tax = serializers.DecimalField(max_digits=14, decimal_places=2)
    tax_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    service_charge = serializers.DecimalField(max_digits=14, decimal_places=2)
    service_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    total = serializers.DecimalField(max_digits=14, decimal_places=2)
    promo_code = serializers.SerializerMethodField()

    def get_promo_code(self, obj):
        return obj.promotion.code if obj.promotion else None


class ReservationRoomSerializer(serializers.ModelSerializer):
    room_number = serializers.CharField(source="room.room_number")
    room_type = serializers.CharField(source="room.room_type.name")

    class Meta:
        model = ReservationRoom
        fields = ["room_number", "room_type", "guests", "price_per_night", "subtotal"]


class ReservationSerializer(serializers.ModelSerializer):
    rooms = ReservationRoomSerializer(source="reservation_rooms", many=True, read_only=True)
    payment = serializers.SerializerMethodField()
    refunds = serializers.SerializerMethodField()

    def get_payment(self, obj):
        """Pembayaran terbaru (dari prefetch, tanpa query tambahan per baris)."""
        latest = max(obj.payments.all(), key=lambda p: p.created_at, default=None)
        return PaymentSummarySerializer(latest).data if latest else None

    def get_refunds(self, obj):
        return RefundSummarySerializer(sorted(obj.refunds.all(), key=lambda r: r.created_at), many=True).data

    class Meta:
        model = Reservation
        fields = [
            "id", "reservation_code", "status", "check_in_date", "check_out_date", "nights", "guest_count",
            "guest_name", "guest_email", "guest_phone", "notes", "rooms", "subtotal", "discount", "tax",
            "tax_rate", "service_charge", "service_rate", "total_price", "hold_expires_at",
            "cancelled_at", "created_at", "payment", "refunds",
        ]
        read_only_fields = fields


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200)


class DecisionSerializer(serializers.Serializer):
    allowed = serializers.BooleanField()
    reason = serializers.CharField()
    hours_before_checkin = serializers.FloatField()
    refund_percent = serializers.DecimalField(max_digits=5, decimal_places=2)
    refund_amount = serializers.DecimalField(max_digits=14, decimal_places=2)


class AvailabilityItemSerializer(serializers.Serializer):
    room_type = RoomTypePublicSerializer()
    available_rooms = serializers.IntegerField()
    can_accommodate = serializers.BooleanField()


# ------------------------------------------------------------------ admin
class HotelSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = HotelSettings
        exclude = ["id"]
        read_only_fields = ["updated_at"]
        extra_kwargs = {
            "tax_rate": {"min_value": 0, "max_value": 100},
            "service_rate": {"min_value": 0, "max_value": 100},
            "hold_minutes": {"min_value": 5, "max_value": 1440},
            "max_nights": {"min_value": 1, "max_value": 365},
            "max_advance_days": {"min_value": 1, "max_value": 1095},
            "max_rooms_per_booking": {"min_value": 1, "max_value": 20},
        }


class PolicyRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CancellationPolicyRule
        fields = ["min_hours_before_checkin", "refund_percent"]


class CancellationPolicySerializer(serializers.ModelSerializer):
    # Dideklarasikan eksplisit: constraint "satu default" ditangani di create/update (bukan validator unik DRF).
    is_default = serializers.BooleanField(required=False, default=False)
    rules = PolicyRuleSerializer(many=True)

    class Meta:
        model = CancellationPolicy
        fields = ["id", "name", "is_default", "min_hours_to_cancel", "rules"]
        read_only_fields = ["id"]
        validators = []

    def validate_rules(self, rules):
        hours = [r["min_hours_before_checkin"] for r in rules]
        if len(set(hours)) != len(hours):
            raise serializers.ValidationError("Batas jam pada aturan tidak boleh duplikat.")
        for r in rules:
            if not (0 <= r["refund_percent"] <= 100):
                raise serializers.ValidationError("Persentase refund harus 0-100.")
        return rules

    def _save_rules(self, policy, rules):
        policy.rules.all().delete()
        CancellationPolicyRule.objects.bulk_create([CancellationPolicyRule(policy=policy, **r) for r in rules])

    def create(self, validated):
        from django.db import transaction

        rules = validated.pop("rules", [])
        with transaction.atomic():
            if validated.get("is_default"):
                CancellationPolicy.objects.filter(is_default=True).update(is_default=False)
            policy = CancellationPolicy.objects.create(**validated)
            self._save_rules(policy, rules)
        return policy

    def update(self, instance, validated):
        from django.db import transaction

        rules = validated.pop("rules", None)
        with transaction.atomic():
            if validated.get("is_default"):
                CancellationPolicy.objects.filter(is_default=True).exclude(pk=instance.pk).update(is_default=False)
            for k, v in validated.items():
                setattr(instance, k, v)
            instance.save()
            if rules is not None:
                self._save_rules(instance, rules)
        return instance
