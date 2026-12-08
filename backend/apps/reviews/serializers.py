from rest_framework import serializers

from apps.reservations.models import Reservation, ReservationStatus

from .models import Review


def display_name(name: str) -> str:
    """Nama publik: kata pertama + inisial berikutnya (privasi)."""
    parts = (name or "").split()
    if not parts:
        return "Tamu"
    return parts[0] + (f" {parts[1][0]}." if len(parts) > 1 else "")


class PublicReviewSerializer(serializers.ModelSerializer):
    reviewer = serializers.SerializerMethodField()
    stay_month = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "rating", "comment", "reviewer", "stay_month", "created_at"]

    def get_reviewer(self, obj):
        return display_name(obj.reservation.guest_name)

    def get_stay_month(self, obj):
        return obj.reservation.check_out_date.strftime("%Y-%m")


class MyReviewSerializer(serializers.ModelSerializer):
    reservation_id = serializers.PrimaryKeyRelatedField(
        source="reservation", queryset=Reservation.objects.all(), write_only=True
    )
    reservation = serializers.UUIDField(source="reservation_id", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "reservation", "reservation_id", "rating", "comment", "status", "created_at", "updated_at"]
        read_only_fields = ["id", "status", "created_at", "updated_at"]

    def validate_rating(self, v):
        if not 1 <= v <= 5:
            raise serializers.ValidationError("Rating harus 1 sampai 5.")
        return v

    def validate_comment(self, v):
        return v.strip()

    def validate(self, attrs):
        request = self.context["request"]
        if self.instance is not None:
            attrs.pop("reservation", None)  # tidak boleh dipindah
            return attrs
        res = attrs["reservation"]
        # Object-level: hanya reservasi milik sendiri (404-ish sebagai pesan generik)
        if res.user_id != request.user.id:
            raise serializers.ValidationError({"reservation_id": ["Reservasi tidak ditemukan."]})
        if res.status != ReservationStatus.CHECKED_OUT:
            raise serializers.ValidationError({"reservation_id": ["Review hanya bisa diberikan setelah menginap selesai (check-out)."]})
        if Review.objects.filter(reservation=res).exists():
            raise serializers.ValidationError({"reservation_id": ["Reservasi ini sudah direview."]})
        return attrs


class AdminReviewSerializer(serializers.ModelSerializer):
    reservation_code = serializers.CharField(source="reservation.reservation_code", read_only=True)
    guest_name = serializers.CharField(source="reservation.guest_name", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "reservation_code", "guest_name", "rating", "comment", "status", "moderation_note", "created_at"]
        read_only_fields = ["id", "reservation_code", "guest_name", "rating", "comment", "created_at"]
