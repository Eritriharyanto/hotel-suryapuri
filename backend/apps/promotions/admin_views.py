from rest_framework import viewsets

from apps.accounts.permissions import IsAdminRole

from .models import Promotion
from .serializers import PromotionAdminSerializer


class AdminPromotionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = PromotionAdminSerializer
    queryset = Promotion.objects.order_by("-created_at")
    filterset_fields = ["status", "discount_type"]
    search_fields = ["code", "name"]
    http_method_names = ["get", "post", "patch", "head", "options"]  # tidak ada hapus: riwayat pemakaian dijaga
