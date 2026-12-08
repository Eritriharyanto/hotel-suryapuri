from rest_framework import serializers

from django.db.backends.postgresql.psycopg_any import DateRange

from .models import Facility, Room, RoomBlock, RoomImage, RoomType


class FacilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = ["id", "name", "description", "icon"]


class RoomImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomImage
        fields = ["id", "image_url", "alt_text", "sort_order"]


def _room_sort_key(number):
    return (0, int(number), "") if number.isdigit() else (1, 0, number)


def room_numbers_of(room_type):
    """Nomor kamar aktif milik tipe ini (mis. ["1","2","3"]). Pakai prefetch `active_rooms` bila ada (hindari N+1)."""
    rooms = getattr(room_type, "active_rooms", None)
    if rooms is None:
        rooms = room_type.rooms.filter(is_active=True)
    return sorted((r.room_number for r in rooms), key=_room_sort_key)


class RoomTypePublicSerializer(serializers.ModelSerializer):
    facilities = FacilitySerializer(many=True, read_only=True)
    images = RoomImageSerializer(many=True, read_only=True)
    room_numbers = serializers.SerializerMethodField()

    class Meta:
        model = RoomType
        fields = ["id", "name", "description", "capacity", "size", "price_per_night", "room_numbers", "facilities", "images"]

    def get_room_numbers(self, obj):
        return room_numbers_of(obj)


class RoomTypeAdminSerializer(serializers.ModelSerializer):
    facilities = FacilitySerializer(many=True, read_only=True)
    images = RoomImageSerializer(many=True, read_only=True)
    facility_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Facility.objects.all(), source="facilities", write_only=True, required=False
    )

    room_numbers = serializers.SerializerMethodField()

    class Meta:
        model = RoomType
        fields = [
            "id", "name", "description", "capacity", "size", "price_per_night", "status", "room_numbers",
            "facilities", "facility_ids", "images", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_room_numbers(self, obj):
        return room_numbers_of(obj)

    def validate_capacity(self, value):
        if value < 1:
            raise serializers.ValidationError("Kapasitas minimal 1.")
        return value

    def validate_price_per_night(self, value):
        if value < 0:
            raise serializers.ValidationError("Harga tidak boleh negatif.")
        return value


class RoomAdminSerializer(serializers.ModelSerializer):
    """READ-ONLY: daftar kamar hotel tetap. Status diubah lewat /api/receptionist/rooms/{id}/status/."""

    room_type_name = serializers.CharField(source="room_type.name", read_only=True)

    class Meta:
        model = Room
        fields = [
            "id", "room_number", "room_type", "room_type_name", "floor", "status", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


class RoomBlockSerializer(serializers.ModelSerializer):
    start_date = serializers.DateField(write_only=True)
    end_date = serializers.DateField(write_only=True, help_text="Tidak termasuk (rentang [) )")
    range_start = serializers.DateField(source="block_range.lower", read_only=True)
    range_end = serializers.DateField(source="block_range.upper", read_only=True)

    class Meta:
        model = RoomBlock
        fields = ["id", "room", "start_date", "end_date", "range_start", "range_end", "reason", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        from apps.reservations.models import ReservationRoom

        start, end = attrs["start_date"], attrs["end_date"]
        if end <= start:
            raise serializers.ValidationError({"end_date": ["Tanggal akhir harus setelah tanggal mulai."]})
        rng = DateRange(start, end, "[)")
        if RoomBlock.objects.filter(room=attrs["room"], block_range__overlap=rng).exists():
            raise serializers.ValidationError("Sudah ada blokir yang tumpang tindih untuk kamar ini.")
        if ReservationRoom.objects.filter(room=attrs["room"], is_active=True, stay_range__overlap=rng).exists():
            raise serializers.ValidationError(
                "Ada reservasi aktif pada rentang ini. Pindahkan/batalkan reservasi tersebut terlebih dulu."
            )
        return attrs

    def create(self, validated_data):
        start, end = validated_data.pop("start_date"), validated_data.pop("end_date")
        validated_data["block_range"] = DateRange(start, end, "[)")
        validated_data["created_by"] = self.context["request"].user
        return super().create(validated_data)
