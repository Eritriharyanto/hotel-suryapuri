from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole

from .models import Payment, Refund, RefundReason
from .serializers import (
    AdminPaymentSerializer, AdminRefundCreateSerializer, AdminRefundSerializer, CompleteManualSerializer,
)
from .services import payments as payment_service
from .services import refunds


class AdminPaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Hanya baca. Tidak ada endpoint untuk 'menandai lunas' secara manual: lunas hanya dari verifikasi gateway."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminPaymentSerializer
    queryset = Payment.objects.select_related("reservation__user").prefetch_related("refunds").order_by("-created_at")
    filterset_fields = ["status", "gateway", "reservation"]
    search_fields = ["payment_code", "reservation__reservation_code", "reservation__guest_email", "reservation__user__email"]
    ordering_fields = ["created_at", "paid_at", "amount"]

    @action(detail=True, methods=["post"])
    def sync(self, request, pk=None):
        payment = self.get_object()
        result = payment_service.sync_payment(payment)
        payment.refresh_from_db()
        return Response({**AdminPaymentSerializer(payment).data, "sync_result": result})


class AdminRefundViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminRefundSerializer
    queryset = Refund.objects.select_related("reservation", "payment").order_by("-created_at")
    filterset_fields = ["status", "reason", "payment", "reservation"]
    search_fields = ["reservation__reservation_code", "payment__payment_code"]

    def create(self, request, *args, **kwargs):
        s = AdminRefundCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment = Payment.objects.filter(pk=s.validated_data["payment"]).first()
        if payment is None:
            raise NotFound()
        refund = refunds.create_refund(
            payment, s.validated_data["amount"], RefundReason.ADMIN, actor=request.user, note=s.validated_data["note"]
        )
        return Response(AdminRefundSerializer(refund).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="complete-manual")
    def complete_manual(self, request, pk=None):
        """Tandai refund selesai setelah admin mentransfer dana secara manual (butuh nomor referensi)."""
        s = CompleteManualSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        refund = refunds.complete_manually(self.get_object().pk, actor=request.user, reference=s.validated_data["reference"])
        return Response(AdminRefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        refund = refunds.retry(self.get_object().pk, actor=request.user)
        return Response(AdminRefundSerializer(refund).data)
