from rest_framework import serializers

from apps.reservations.models import Reservation, ReservationRoom, ReservationStatusHistory
from apps.rooms.models import Room

from . import crypto
from .models import CheckIn, CheckOut, IdentityType


class StaffRoomLinkSerializer(serializers.ModelSerializer):
    room_id = serializers.IntegerField(source="room.pk")
    room_number = serializers.CharField(source="room.room_number")
    room_type = serializers.CharField(source="room.room_type.name")
    room_type_id = serializers.IntegerField(source="room.room_type_id")
    room_status = serializers.CharField(source="room.status")

    class Meta:
        model = ReservationRoom
        fields = ["room_id", "room_number", "room_type", "room_type_id", "room_status", "guests", "price_per_night", "subtotal", "is_active"]


class CheckInSerializer(serializers.ModelSerializer):
    receptionist = serializers.CharField(source="receptionist.name")
    identity_masked = serializers.SerializerMethodField()

    class Meta:
        model = CheckIn
        fields = ["check_in_at", "receptionist", "identity_type", "identity_masked", "notes", "early_override_reason"]

    def get_identity_masked(self, obj):  # nomor lengkap TIDAK pernah dikirim lewat API
        return crypto.mask(obj.identity_last4)


class CheckOutSerializer(serializers.ModelSerializer):
    receptionist = serializers.CharField(source="receptionist.name")

    class Meta:
        model = CheckOut
        fields = ["check_out_at", "receptionist", "notes"]


class HistorySerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = ReservationStatusHistory
        fields = ["from_status", "to_status", "actor", "reason", "created_at"]

    def get_actor(self, obj):
        return obj.actor.name if obj.actor else "Sistem"


def _payment_brief(r):
    latest_paid = next((p for p in sorted(r.payments.all(), key=lambda p: p.created_at, reverse=True) if p.status == "paid"), None)
    latest = latest_paid or max(r.payments.all(), key=lambda p: p.created_at, default=None)
    if latest is None:
        return None
    return {"status": latest.status, "amount": latest.amount, "payment_method": latest.payment_method, "paid_at": latest.paid_at}


class StaffReservationSerializer(serializers.ModelSerializer):
    rooms = StaffRoomLinkSerializer(source="reservation_rooms", many=True, read_only=True)
    payment = serializers.SerializerMethodField()
    check_in_info = serializers.SerializerMethodField()
    check_out_info = serializers.SerializerMethodField()

    def get_payment(self, obj):
        return _payment_brief(obj)

    def get_check_in_info(self, obj):
        ci = getattr(obj, "check_in", None)
        return CheckInSerializer(ci).data if ci else None

    def get_check_out_info(self, obj):
        co = getattr(obj, "check_out", None)
        return CheckOutSerializer(co).data if co else None

    class Meta:
        model = Reservation
        fields = [
            "id", "reservation_code", "status", "check_in_date", "check_out_date", "nights", "guest_count",
            "guest_name", "guest_email", "guest_phone", "total_price", "rooms", "payment", "check_in_info",
            "check_out_info", "created_at",
        ]
        read_only_fields = fields


class StaffReservationDetailSerializer(StaffReservationSerializer):
    history = HistorySerializer(many=True, read_only=True)
    check_in_blockers = serializers.SerializerMethodField()

    def get_check_in_blockers(self, obj):
        return self.context.get("blockers", [])

    class Meta(StaffReservationSerializer.Meta):
        fields = [*StaffReservationSerializer.Meta.fields, "notes", "subtotal", "discount", "tax", "service_charge",
                  "history", "check_in_blockers"]
        read_only_fields = fields


class CheckInRequestSerializer(serializers.Serializer):
    reservation_id = serializers.UUIDField()
    identity_type = serializers.ChoiceField(choices=IdentityType.choices)
    identity_number = serializers.CharField(max_length=40, trim_whitespace=True)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")
    override_reason = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")


class CheckOutRequestSerializer(serializers.Serializer):
    reservation_id = serializers.UUIDField()
    notes = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")


class ReassignSerializer(serializers.Serializer):
    from_room = serializers.IntegerField(min_value=1)
    to_room = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")


class RoomStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[Room.Status.AVAILABLE, Room.Status.UNAVAILABLE])
