from datetime import timedelta

import django_filters
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsStaffRole
from apps.payments.models import PaymentStatus
from apps.reservations.models import Reservation, ReservationRoom, ReservationStatus as RS
from apps.reservations.services.availability import available_rooms
from apps.rooms.models import Room, RoomBlock

from .serializers import (
    CheckInRequestSerializer, CheckInSerializer, CheckOutRequestSerializer, CheckOutSerializer, ReassignSerializer,
    RoomStatusSerializer, StaffReservationDetailSerializer, StaffReservationSerializer,
)
from .services import rooms as room_service
from .services import stays


def _base_qs():
    return (
        Reservation.objects.select_related("check_in__receptionist", "check_out__receptionist")
        .prefetch_related("reservation_rooms__room__room_type", "payments")
        .order_by("check_in_date", "reservation_code")
    )


def check_in_blockers(r, now=None):
    """Alasan check-in belum bisa dilakukan SEKARANG (hanya informasi untuk UI; aturan sebenarnya ditegakkan service)."""
    today = timezone.localdate(now)
    out = []
    if r.status == RS.WAITING_PAYMENT:
        out.append({"code": "not_paid", "message": "Reservasi belum dibayar."})
    elif r.status == RS.CHECKED_IN:
        out.append({"code": "already_checked_in", "message": "Tamu sudah check-in."})
    elif r.status != RS.CONFIRMED:
        out.append({"code": "invalid_status", "message": f"Status reservasi: {r.status}."})
    else:
        if not any(p.status == PaymentStatus.PAID and p.amount >= r.total_price for p in r.payments.all()):
            out.append({"code": "not_paid", "message": "Pembayaran lunas terverifikasi tidak ditemukan."})
        if today >= r.check_out_date:
            out.append({"code": "stay_ended", "message": "Tanggal menginap sudah lewat."})
        elif today < r.check_in_date:
            out.append({"code": "early", "message": f"Check-in dijadwalkan {r.check_in_date:%d-%m-%Y}. Check-in lebih awal butuh persetujuan admin."})
        bad = [x.room.room_number for x in r.reservation_rooms.all() if x.is_active and x.room.status != Room.Status.AVAILABLE]
        if bad:
            out.append({"code": "room_not_ready", "message": f"Kamar belum siap: {', '.join(bad)}."})
    return out


class StaffReservationFilter(django_filters.FilterSet):
    check_in_from = django_filters.DateFilter(field_name="check_in_date", lookup_expr="gte")
    check_in_to = django_filters.DateFilter(field_name="check_in_date", lookup_expr="lte")
    check_out_from = django_filters.DateFilter(field_name="check_out_date", lookup_expr="gte")
    check_out_to = django_filters.DateFilter(field_name="check_out_date", lookup_expr="lte")
    scope = django_filters.CharFilter(method="filter_scope")

    class Meta:
        model = Reservation
        fields = ["status", "check_in_date", "check_out_date"]

    def filter_scope(self, qs, name, value):
        today = timezone.localdate()
        if value == "arrivals_today":
            return qs.filter(status=RS.CONFIRMED, check_in_date=today)
        if value == "late_arrivals":
            return qs.filter(status=RS.CONFIRMED, check_in_date__lt=today, check_out_date__gt=today)
        if value == "departures_today":
            return qs.filter(status=RS.CHECKED_IN, check_out_date=today)
        if value == "overdue_departures":
            return qs.filter(status=RS.CHECKED_IN, check_out_date__lt=today)
        if value == "in_house":
            return qs.filter(status=RS.CHECKED_IN)
        if value == "upcoming":
            return qs.filter(status=RS.CONFIRMED, check_in_date__gte=today)
        return qs


class StaffReservationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStaffRole]
    serializer_class = StaffReservationSerializer
    filterset_class = StaffReservationFilter
    search_fields = ["reservation_code", "guest_name", "guest_email", "guest_phone"]
    ordering_fields = ["check_in_date", "check_out_date", "created_at"]

    def get_queryset(self):
        return _base_qs()

    def get_serializer_class(self):
        return StaffReservationDetailSerializer if self.action in ("retrieve", "lookup") else StaffReservationSerializer

    def _detail(self, obj):
        obj = _base_qs().prefetch_related("history__actor").get(pk=obj.pk)
        return StaffReservationDetailSerializer(obj, context={"blockers": check_in_blockers(obj), "request": self.request}).data

    def retrieve(self, request, *args, **kwargs):
        return Response(self._detail(self.get_object()))

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """GET /reservations/lookup/?code=HTL-XXXXXXXX : cari persis berdasarkan kode booking."""
        code = (request.query_params.get("code") or "").strip().upper()
        obj = _base_qs().filter(reservation_code=code).first() if code else None
        if obj is None:
            raise NotFound("Kode booking tidak ditemukan.")
        return Response(self._detail(obj))

    @action(detail=True, methods=["get"], url_path="receipt")
    def receipt(self, request, pk=None):
        """Receipt PDF untuk dicetak/diunduh resepsionis (hanya bila pembayaran sudah lunas)."""
        from apps.payments.services.receipt import receipt_payment_for
        from apps.reservations.views import pdf_response

        payment = receipt_payment_for(self.get_object())
        if payment is None:
            raise NotFound("Receipt belum tersedia: pembayaran belum lunas atau reservasi sudah tidak aktif.")
        return pdf_response(payment)

    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request, pk=None):
        stays.mark_no_show(self.get_object().pk, actor=request.user)
        return Response(self._detail(_base_qs().get(pk=pk)))

    @action(detail=True, methods=["post"], url_path="reassign-room")
    def reassign_room(self, request, pk=None):
        s = ReassignSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        stays.reassign_room(self.get_object().pk, actor=request.user, from_room_id=s.validated_data["from_room"],
                            to_room_id=s.validated_data["to_room"], reason=s.validated_data["reason"])
        return Response(self._detail(_base_qs().get(pk=pk)))


class CheckInView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request):
        s = CheckInRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        record = stays.check_in(d["reservation_id"], actor=request.user, identity_type=d["identity_type"],
                                identity_number=d["identity_number"], notes=d["notes"], override_reason=d["override_reason"])
        return Response(CheckInSerializer(record).data, status=201)


class CheckOutView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request):
        s = CheckOutRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        record = stays.check_out(s.validated_data["reservation_id"], actor=request.user, notes=s.validated_data["notes"])
        return Response(CheckOutSerializer(record).data, status=201)


class DashboardView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        today = timezone.localdate()
        res = Reservation.objects
        rooms = Room.objects.filter(is_active=True)
        by_status = {s: 0 for s in Room.Status.values}
        for row in rooms.values("status").annotate(n=Count("id")):
            by_status[row["status"]] = row["n"]
        in_house = res.filter(status=RS.CHECKED_IN)
        return Response({
            "date": today,
            "arrivals_today": res.filter(status=RS.CONFIRMED, check_in_date=today).count(),
            "arrivals_checked_in_today": res.filter(check_in__check_in_at__date=today).count(),
            "late_arrivals": res.filter(status=RS.CONFIRMED, check_in_date__lt=today, check_out_date__gt=today).count(),
            "arrivals_tomorrow": res.filter(status=RS.CONFIRMED, check_in_date=today + timedelta(days=1)).count(),
            "departures_today": res.filter(status=RS.CHECKED_IN, check_out_date=today).count(),
            "overdue_departures": res.filter(status=RS.CHECKED_IN, check_out_date__lt=today).count(),
            "in_house_reservations": in_house.count(),
            "in_house_guests": in_house.aggregate(n=Sum("guest_count"))["n"] or 0,
            "new_reservations_today": res.filter(created_at__date=today).count(),
            "rooms": {"total": rooms.count(), **by_status},
        })


class StaffRoomViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStaffRole]
    pagination_class = None
    filterset_fields = ["status", "room_type", "floor"]

    def get_queryset(self):
        return Room.objects.filter(is_active=True).select_related("room_type").order_by("room_number")

    @staticmethod
    def _date_status(rooms, day):
        """Status tiap kamar pada MALAM tanggal `day`: available, atau unavailable + alasan (manual/booked/blocked)."""
        from datetime import date as date_cls

        try:
            d = date_cls.fromisoformat(day)
        except ValueError:
            raise ValidationError({"date": ["Format tanggal harus YYYY-MM-DD."]})
        ids = [x.pk for x in rooms]
        free = set(available_rooms(d, d + timedelta(days=1), base=Room.objects.filter(pk__in=ids)).values_list("pk", flat=True))
        blocked = set(RoomBlock.objects.filter(room__in=ids, block_range__contains=d).values_list("room_id", flat=True))
        out = {}
        for x in rooms:
            if x.pk in free:
                out[x.pk] = ("available", None)
            elif x.status == Room.Status.UNAVAILABLE:
                out[x.pk] = ("unavailable", "manual")
            elif x.pk in blocked:
                out[x.pk] = ("unavailable", "blocked")
            else:
                out[x.pk] = ("unavailable", "booked")
        return out

    def list(self, request, *args, **kwargs):
        rooms = list(self.filter_queryset(self.get_queryset()))
        day = request.query_params.get("date")
        date_status = self._date_status(rooms, day) if day else None
        today = timezone.localdate()
        links = (
            ReservationRoom.objects.filter(is_active=True, reservation__status__in=[RS.CHECKED_IN, RS.CONFIRMED],
                                           stay_range__endswith__gt=today, room__in=rooms)
            .select_related("reservation").order_by("stay_range")
        )
        current, upcoming = {}, {}
        for link in links:
            r = link.reservation
            brief = {"reservation_id": str(r.pk), "reservation_code": r.reservation_code, "guest_name": r.guest_name,
                     "check_in_date": r.check_in_date, "check_out_date": r.check_out_date}
            if r.status == RS.CHECKED_IN:
                current[link.room_id] = brief
            else:
                upcoming.setdefault(link.room_id, brief)  # urut stay_range: yang terdekat dulu
        return Response([
            {"id": x.pk, "room_number": x.room_number, "room_type": x.room_type.name, "room_type_id": x.room_type_id,
             "floor": x.floor, "status": x.status, "current_stay": current.get(x.pk), "next_arrival": upcoming.get(x.pk),
             **({"date_status": date_status[x.pk][0], "date_reason": date_status[x.pk][1]} if date_status else {})}
            for x in rooms
        ])

    @action(detail=True, methods=["patch"], url_path="status")
    def set_status(self, request, pk=None):
        s = RoomStatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        room = room_service.set_room_status(int(pk), s.validated_data["status"], actor=request.user)
        return Response({"id": room.pk, "room_number": room.room_number, "status": room.status})
