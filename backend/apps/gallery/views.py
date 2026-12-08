from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny

from apps.accounts.permissions import IsAdminRole
from apps.operations.services import audit
from apps.rooms.models import RoomImage

from .models import GalleryImage
from .serializers import GalleryImageSerializer, PublicGallerySerializer, RoomImageAdminSerializer
from .services.images import remove_image


class PublicGalleryViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    serializer_class = PublicGallerySerializer
    pagination_class = None
    queryset = GalleryImage.objects.filter(is_active=True)  # maksimal 30 baris (dibatasi saat unggah)


class _ImageAdminViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    target_type = ""

    def perform_create(self, serializer):
        obj = serializer.save()
        audit.record(self.request.user, f"{self.target_type}.upload", self.target_type, obj.pk)

    def perform_destroy(self, instance):
        key, pk = instance.storage_key, instance.pk
        with transaction.atomic():
            instance.delete()
            audit.record(self.request.user, f"{self.target_type}.delete", self.target_type, pk)
            transaction.on_commit(lambda: remove_image(key))


class AdminGalleryViewSet(_ImageAdminViewSet):
    serializer_class = GalleryImageSerializer
    queryset = GalleryImage.objects.all()
    pagination_class = None
    target_type = "gallery_image"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]


class AdminRoomImageViewSet(_ImageAdminViewSet):
    serializer_class = RoomImageAdminSerializer
    queryset = RoomImage.objects.select_related("room_type")
    filterset_fields = ["room_type"]
    pagination_class = None
    target_type = "room_image"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
