from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsAdminRole, IsCustomer

from .models import Payment
from .serializers import PaymentCreateSerializer, PaymentSerializer
from .services import payments as payment_service
from .services import webhook


class PaymentCreateView(APIView):
    """POST /api/payments/create/ : buat (atau lanjutkan) pembayaran untuk reservasi MILIK SENDIRI.
    Jumlah selalu diambil dari reservasi di database, tidak pernah dari request."""

    permission_classes = [IsCustomer]
    throttle_scope = "payment_create"

    def post(self, request):
        s = PaymentCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        payment, created = payment_service.create_payment(user=request.user, reservation_id=s.validated_data["reservation_id"])
        return Response(PaymentSerializer(payment).data, status=201 if created else 200)


class PaymentViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """GET /api/payments/{id}/ : status dibaca dari database (diisi webhook/rekonsiliasi), bukan dari frontend."""

    permission_classes = [IsCustomer | IsAdminRole]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        qs = Payment.objects.select_related("reservation")
        return qs if self.request.user.role == Role.ADMIN else qs.filter(reservation__user=self.request.user)

    def get_throttles(self):
        self.throttle_scope = "payment_refresh" if self.action == "sync" else None
        return super().get_throttles()

    @action(detail=True, methods=["post"])
    def sync(self, request, pk=None):
        """Tanyakan status TERBARU langsung ke gateway (server ke server). Berguna bila webhook belum sampai."""
        payment = self.get_object()  # 404 bila bukan milik user
        result = payment_service.sync_payment(payment)
        payment.refresh_from_db()
        return Response({**PaymentSerializer(payment).data, "sync_result": result})


class WebhookView(APIView):
    """POST /api/payments/webhook/ : publik (dipanggil gateway), dijaga signature + verifikasi ke gateway.
    Tanpa autentikasi cookie, sehingga tidak terkena CSRF."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "webhook"

    def post(self, request):
        http_status, result = webhook.handle_notification(request.data)
        return Response({"status": result}, status=http_status)
