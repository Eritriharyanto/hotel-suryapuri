import django_filters
from django.db.models import Prefetch
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from apps.accounts.permissions import IsAdminRole

from .models import Facility, Room, RoomBlock, RoomType
from .serializers import (
    FacilitySerializer,
    RoomBlockSerializer,
    RoomAdminSerializer,
    RoomTypeAdminSerializer,
    RoomTypePublicSerializer,
)


class RoomTypeFilter(django_filters.FilterSet):
    min_capacity = django_filters.NumberFilter(field_name="capacity", lookup_expr="gte")
    min_price = django_filters.NumberFilter(field_name="price_per_night", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price_per_night", lookup_expr="lte")
    facility = django_filters.NumberFilter(field_name="facilities__id")

    class Meta:
        model = RoomType
        fields = ["min_capacity", "min_price", "max_price", "facility"]


def with_active_rooms():
    """Prefetch kamar aktif ke `active_rooms` (dipakai room_numbers di serializer)."""
    return Prefetch("rooms", queryset=Room.objects.filter(is_active=True), to_attr="active_rooms")


class PublicRoomTypeViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/rooms/ dan /api/rooms/{id}/ : tipe kamar aktif (publik)."""

    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = RoomTypePublicSerializer
    filterset_class = RoomTypeFilter
    search_fields = ["name", "description"]
    ordering_fields = ["price_per_night", "capacity", "name"]

    def get_queryset(self):
        return (
            RoomType.objects.filter(status=RoomType.Status.ACTIVE)
            .prefetch_related("facilities", "images", with_active_rooms())
            .distinct()
        )


class AdminRoomTypeViewSet(viewsets.ModelViewSet):
    """Daftar tipe kamar TETAP (sesuai daftar harga hotel): admin hanya boleh mengubah (harga, deskripsi, fasilitas, status),
    tidak menambah atau menghapus tipe."""

    permission_classes = [IsAdminRole]
    serializer_class = RoomTypeAdminSerializer
    http_method_names = ["get", "put", "patch", "head", "options"]
    queryset = RoomType.objects.prefetch_related("facilities", "images", with_active_rooms()).order_by("name")
    filterset_fields = ["status"]
    search_fields = ["name"]
    ordering_fields = ["name", "price_per_night", "capacity"]


class AdminFacilityViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = FacilitySerializer
    queryset = Facility.objects.all()
    search_fields = ["name"]


class AdminRoomViewSet(viewsets.ReadOnlyModelViewSet):
    """Daftar kamar TETAP, hanya baca. Tidak ada tambah/hapus stok kamar lewat API.
    Ketersediaan (available/unavailable) diubah lewat PATCH /api/receptionist/rooms/{id}/status/ (resepsionis atau admin)."""

    permission_classes = [IsAdminRole]
    serializer_class = RoomAdminSerializer
    queryset = Room.objects.select_related("room_type").order_by("room_number")
    filterset_fields = ["room_type", "status", "is_active", "floor"]
    search_fields = ["room_number"]
    ordering_fields = ["room_number", "floor"]


class AdminRoomBlockViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = RoomBlockSerializer
    queryset = RoomBlock.objects.select_related("room").order_by("-created_at")
    filterset_fields = ["room"]
    http_method_names = ["get", "post", "delete", "head", "options"]
