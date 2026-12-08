from django.http import HttpResponse
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer

from .models import Reservation
from .serializers import (
    AvailabilityItemSerializer,
    AvailabilityQuerySerializer,
    CancelSerializer,
    DecisionSerializer,
    IDEMPOTENCY_RE,
    QuoteRequestSerializer,
    QuoteSerializer,
    ReservationCreateSerializer,
    ReservationSerializer,
)
from apps.payments.services.receipt import receipt_payment_for

from .services import booking, cancellation
from .services.availability import availability_by_type
from .services.stay import validate_stay
from .models import HotelSettings


def mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:2]}{'*' * max(len(name) - 2, 1)}@{domain}"


def pdf_response(payment):
    from apps.payments.services.receipt import build_receipt_pdf, receipt_filename

    resp = HttpResponse(build_receipt_pdf(payment), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{receipt_filename(payment)}"'
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


class AvailabilityView(APIView):
    """GET /api/rooms/availability/?check_in_date=&check_out_date=&guests= (publik)."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "availability"

    def get(self, request):
        q = AvailabilityQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        d = q.validated_data
        nights = validate_stay(d["check_in_date"], d["check_out_date"], d["guests"], HotelSettings.get())
        results = availability_by_type(d["check_in_date"], d["check_out_date"], d["guests"])
        return Response(
            {
                "check_in_date": d["check_in_date"],
                "check_out_date": d["check_out_date"],
                "nights": nights,
                "results": AvailabilityItemSerializer(results, many=True, context={"request": request}).data,
            }
        )


class ReservationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Semua endpoint hanya untuk customer dan hanya untuk reservasi MILIKNYA (milik orang lain = 404)."""

    permission_classes = [IsCustomer]
    serializer_class = ReservationSerializer
    filterset_fields = ["status"]
    ordering_fields = ["created_at", "check_in_date"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Reservation.objects.filter(user=self.request.user).prefetch_related(
            "reservation_rooms__room__room_type", "payments", "refunds"
        )

    def get_throttles(self):
        self.throttle_scope = {"create": "reservation_create", "quote": "quote", "send_receipt": "receipt_email"}.get(self.action)
        return super().get_throttles()

    def create(self, request):
        key = request.headers.get("Idempotency-Key", "")
        if not IDEMPOTENCY_RE.match(key):
            raise ValidationError({"Idempotency-Key": ["Header wajib: 8-64 karakter huruf/angka/_/-."]})
        s = ReservationCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        reservation, created = booking.create_reservation(user=request.user, idempotency_key=key, **s.to_services())
        reservation = self.get_queryset().get(pk=reservation.pk)
        response = Response(ReservationSerializer(reservation).data, status=201 if created else 200)
        if not created:
            response["Idempotent-Replayed"] = "true"
        return response

    @action(detail=False, methods=["post"])
    def quote(self, request):
        s = QuoteRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        quote = booking.build_quote(user=request.user, **s.to_services())
        return Response(QuoteSerializer(quote).data)

    @action(detail=True, methods=["get"], url_path="receipt")
    def receipt(self, request, pk=None):
        """Unduh receipt PDF. Hanya pemilik reservasi (queryset sudah dibatasi) dan hanya bila pembayaran sudah lunas."""
        payment = receipt_payment_for(self.get_object())
        if payment is None:
            raise NotFound("Receipt belum tersedia: pembayaran belum lunas atau reservasi sudah tidak aktif.")
        return pdf_response(payment)

    @action(detail=True, methods=["post"], url_path="send-receipt")
    def send_receipt(self, request, pk=None):
        """Kirim ulang email konfirmasi + receipt PDF ke email konfirmasi reservasi (dibatasi 10/jam)."""
        reservation = self.get_object()
        payment = receipt_payment_for(reservation)
        if payment is None:
            raise NotFound("Receipt belum tersedia: pembayaran belum lunas atau reservasi sudah tidak aktif.")
        from apps.payments.tasks import send_receipt_email_task

        send_receipt_email_task.delay(str(payment.pk), True)
        return Response({"status": "queued", "sent_to": mask_email(reservation.guest_email)}, status=202)

    @action(detail=True, methods=["get"], url_path="cancellation-preview")
    def cancellation_preview(self, request, pk=None):
        decision = cancellation.evaluate(self.get_object())
        return Response(DecisionSerializer(decision).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reservation = self.get_object()  # 404 bila bukan milik user
        s = CancelSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        decision = cancellation.cancel_reservation(
            reservation.pk, actor=request.user, reason=s.validated_data.get("reason", "")
        )
        reservation = self.get_queryset().get(pk=reservation.pk)
        return Response(
            {"reservation": ReservationSerializer(reservation).data, "refund": DecisionSerializer(decision).data}
        )
