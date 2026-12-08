from django.utils import timezone
from rest_framework import serializers

from .models import Payment, PaymentStatus, Refund


def _can_pay(payment):
    return payment.status == PaymentStatus.PENDING and bool(payment.snap_token) and payment.expired_at > timezone.now()


class PaymentSerializer(serializers.ModelSerializer):
    """Untuk pemilik pembayaran. Token Snap hanya dikirim selama masih bisa dipakai."""

    reservation_code = serializers.CharField(source="reservation.reservation_code", read_only=True)
    can_pay = serializers.SerializerMethodField()
    snap_token = serializers.SerializerMethodField()
    redirect_url = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id", "reservation", "reservation_code", "payment_code", "amount", "status", "payment_method",
            "paid_at", "expired_at", "refunded_amount", "can_pay", "snap_token", "redirect_url", "created_at",
        ]
        read_only_fields = fields

    def get_can_pay(self, obj):
        return _can_pay(obj)

    def get_snap_token(self, obj):
        return obj.snap_token if _can_pay(obj) else None

    def get_redirect_url(self, obj):
        return obj.redirect_url if _can_pay(obj) else None


class PaymentCreateSerializer(serializers.Serializer):
    reservation_id = serializers.UUIDField()


class PaymentSummarySerializer(serializers.ModelSerializer):
    """Ringkas, ditempel pada detail reservasi."""

    can_pay = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ["id", "status", "amount", "payment_method", "paid_at", "expired_at", "can_pay"]
        read_only_fields = fields

    def get_can_pay(self, obj):
        return _can_pay(obj)


class RefundSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ["id", "amount", "status", "created_at", "completed_at"]
        read_only_fields = fields


# ---------------------------------------------------------------- admin
class AdminRefundSerializer(serializers.ModelSerializer):
    reservation_code = serializers.CharField(source="reservation.reservation_code", read_only=True)
    payment_code = serializers.CharField(source="payment.payment_code", read_only=True)

    class Meta:
        model = Refund
        fields = [
            "id", "reservation", "reservation_code", "payment", "payment_code", "amount", "status", "reason",
            "gateway_refund_id", "failure_detail", "note", "created_at", "completed_at",
        ]
        read_only_fields = fields


class AdminPaymentSerializer(serializers.ModelSerializer):
    reservation_code = serializers.CharField(source="reservation.reservation_code", read_only=True)
    customer_email = serializers.CharField(source="reservation.user.email", read_only=True)
    refunds = RefundSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "reservation", "reservation_code", "customer_email", "payment_code", "amount", "gateway",
            "gateway_transaction_id", "payment_method", "status", "status_detail", "paid_at", "expired_at",
            "refunded_amount", "refunds", "created_at",
        ]
        read_only_fields = fields


class AdminRefundCreateSerializer(serializers.Serializer):
    payment = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=1)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")


class CompleteManualSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=100)
