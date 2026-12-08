from django.db.models import Avg, Count
from django_filters import rest_framework as filters
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, IsCustomer
from apps.operations.services import audit

from .models import Review
from .serializers import AdminReviewSerializer, MyReviewSerializer, PublicReviewSerializer


class ReviewFilter(filters.FilterSet):
    room_type = filters.NumberFilter(method="by_room_type")

    class Meta:
        model = Review
        fields = ["rating"]

    def by_room_type(self, qs, name, value):
        return qs.filter(reservation__reservation_rooms__room__room_type_id=value).distinct()


class PublicReviewViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Review yang dipublikasikan. Filter ?room_type=<id>. /summary/ untuk rata-rata & sebaran bintang."""

    permission_classes = [AllowAny]
    authentication_classes: list = []
    serializer_class = PublicReviewSerializer
    filterset_class = ReviewFilter
    ordering = ["-created_at"]
    queryset = Review.objects.filter(status=Review.Status.PUBLISHED).select_related("reservation")

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.filter_queryset(self.get_queryset()).order_by()
        agg = qs.aggregate(avg=Avg("rating"), count=Count("id", distinct=True))
        dist = {str(i): 0 for i in range(1, 6)}
        for row in qs.values("rating").annotate(n=Count("id", distinct=True)):
            dist[str(row["rating"])] = row["n"]
        return Response({"average": round(float(agg["avg"]), 2) if agg["avg"] else None, "count": agg["count"], "distribution": dist})


class MyReviewViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsCustomer]
    serializer_class = MyReviewSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["reservation"]

    def get_queryset(self):
        return Review.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AdminReviewViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Moderasi: hanya ubah status (published/hidden) + catatan. Isi review tidak bisa diedit admin."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminReviewSerializer
    queryset = Review.objects.select_related("reservation")
    filterset_fields = ["status", "rating"]
    search_fields = ["comment", "reservation__reservation_code", "reservation__guest_name"]
    http_method_names = ["get", "patch", "head", "options"]

    def perform_update(self, serializer):
        obj = serializer.save(moderated_by=self.request.user)
        audit.record(self.request.user, "review.moderate", "review", obj.pk, status=obj.status)
