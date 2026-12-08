"""Laporan admin. Semua angka dihitung di server dari data transaksi, bukan dari frontend.

Definisi (agar angka bisa diaudit):
- Revenue bruto   : jumlah Payment.amount yang paid_at-nya jatuh pada rentang (status paid atau refunded).
- Refund          : jumlah Refund berstatus completed yang completed_at-nya pada rentang.
- Revenue bersih  : bruto - refund.  Revenue dicatat pada tanggal PEMBAYARAN (cash basis), bukan tanggal menginap.
- Reservasi       : dihitung pada tanggal dibuat (created_at).
- Okupansi        : room-night terjual / (kamar aktif x jumlah hari). Room-night = reservasi berstatus
                    confirmed/checked_in/checked_out pada rentang menginap [check_in, check_out).
  ASSUMPTION: jumlah kamar historis tidak dicatat, memakai jumlah kamar aktif saat ini sebagai penyebut.
- Pembatalan      : transisi ke cancelled/expired/no_show (ReservationStatusHistory) pada rentang.
- Tipe populer    : room-night terjual per tipe kamar (kriteria status sama dengan okupansi).
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.backends.postgresql.psycopg_any import DateRange
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.payments.models import Payment, PaymentStatus, Refund, RefundStatus
from apps.reservations.models import Reservation, ReservationRoom, ReservationStatus as RS, ReservationStatusHistory
from apps.rooms.models import Room

MAX_DAYS = 366
SOLD_STATUSES = [RS.CONFIRMED, RS.CHECKED_IN, RS.CHECKED_OUT]


class ReportRangeError(ValueError):
    pass


def resolve_range(preset: str | None, start: date | None, end: date | None) -> tuple[date, date]:
    """Rentang inklusif [start, end] dalam zona waktu hotel."""
    today = timezone.localdate()
    preset = preset or "month"
    if preset == "today":
        return today, today
    if preset == "week":  # Senin..hari ini
        return today - timedelta(days=today.weekday()), today
    if preset == "month":
        return today.replace(day=1), today
    if preset == "custom":
        if not start or not end:
            raise ReportRangeError("Rentang kustom memerlukan start dan end.")
        if end < start:
            raise ReportRangeError("Tanggal akhir tidak boleh sebelum tanggal awal.")
        if (end - start).days + 1 > MAX_DAYS:
            raise ReportRangeError(f"Rentang maksimal {MAX_DAYS} hari.")
        return start, end
    raise ReportRangeError("Preset tidak dikenal (today, week, month, custom).")


def _bounds(start: date, end: date):
    tz = timezone.get_current_timezone()
    return (
        timezone.make_aware(datetime.combine(start, time.min), tz),
        timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), tz),
    )


def _days(start, end):
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def _money(v) -> int:
    return int(Decimal(v or 0))


def build_report(start: date, end: date) -> dict:
    lo, hi = _bounds(start, end)
    days = _days(start, end)

    # ---- revenue
    paid = Payment.objects.filter(paid_at__gte=lo, paid_at__lt=hi, status__in=[PaymentStatus.PAID, PaymentStatus.REFUNDED])
    gross_by_day = {r["d"]: r["t"] for r in paid.annotate(d=TruncDate("paid_at")).values("d").annotate(t=Sum("amount"))}
    refunds = Refund.objects.filter(status=RefundStatus.COMPLETED, completed_at__gte=lo, completed_at__lt=hi)
    refund_by_day = {r["d"]: r["t"] for r in refunds.annotate(d=TruncDate("completed_at")).values("d").annotate(t=Sum("amount"))}
    revenue_series = [
        {"date": d, "gross": _money(gross_by_day.get(d)), "refund": _money(refund_by_day.get(d)),
         "net": _money(gross_by_day.get(d)) - _money(refund_by_day.get(d))}
        for d in days
    ]
    gross = sum(x["gross"] for x in revenue_series)
    refunded = sum(x["refund"] for x in revenue_series)

    # ---- reservasi
    created = Reservation.objects.filter(created_at__gte=lo, created_at__lt=hi)
    created_by_day = {r["d"]: r["n"] for r in created.annotate(d=TruncDate("created_at")).values("d").annotate(n=Count("id"))}
    by_status = {s: 0 for s in RS.values}
    for r in created.values("status").annotate(n=Count("id")):
        by_status[r["status"]] = r["n"]

    # ---- okupansi & tipe populer (room-night pada rentang)
    total_rooms = Room.objects.filter(is_active=True).count()
    links = ReservationRoom.objects.filter(
        reservation__status__in=SOLD_STATUSES, stay_range__overlap=DateRange(start, end + timedelta(days=1), "[)")
    ).values_list("stay_range", "room__room_type__name")
    sold_by_day = {d: 0 for d in days}
    type_nights: dict[str, int] = {}
    for rng, type_name in links:
        a, b = max(rng.lower, start), min(rng.upper, end + timedelta(days=1))
        for i in range((b - a).days):
            sold_by_day[a + timedelta(days=i)] += 1
            type_nights[type_name] = type_nights.get(type_name, 0) + 1
    occupancy_series = [
        {"date": d, "sold": sold_by_day[d], "rate": round(sold_by_day[d] / total_rooms * 100, 1) if total_rooms else 0}
        for d in days
    ]
    sold_total = sum(sold_by_day.values())
    capacity = total_rooms * len(days)

    # ---- pembatalan
    cx = ReservationStatusHistory.objects.filter(
        created_at__gte=lo, created_at__lt=hi, to_status__in=[RS.CANCELLED, RS.EXPIRED, RS.NO_SHOW]
    )
    cx_counts = {s: 0 for s in (RS.CANCELLED, RS.EXPIRED, RS.NO_SHOW)}
    for r in cx.values("to_status").annotate(n=Count("reservation_id", distinct=True)):
        cx_counts[r["to_status"]] = r["n"]
    created_total = created.count()

    # ---- pembayaran (dibuat pada rentang)
    pay_status = {s: 0 for s in PaymentStatus.values}
    for r in Payment.objects.filter(created_at__gte=lo, created_at__lt=hi).values("status").annotate(n=Count("id")):
        pay_status[r["status"]] = r["n"]
    method = [
        {"method": r["payment_method"] or "-", "count": r["n"], "amount": _money(r["t"])}
        for r in paid.values("payment_method").annotate(n=Count("id"), t=Sum("amount")).order_by("-t")
    ]

    popular = sorted(({"room_type": k, "room_nights": v} for k, v in type_nights.items()), key=lambda x: -x["room_nights"])

    return {
        "range": {"start": start, "end": end, "days": len(days)},
        "totals": {
            "revenue_gross": gross, "refunded": refunded, "revenue_net": gross - refunded,
            "reservations_created": created_total,
            "room_nights_sold": sold_total,
            "occupancy_rate": round(sold_total / capacity * 100, 1) if capacity else 0,
            "cancellation_rate": round(sum(cx_counts.values()) / created_total * 100, 1) if created_total else 0,
        },
        "revenue": revenue_series,
        "reservations": {"by_day": [{"date": d, "count": created_by_day.get(d, 0)} for d in days], "by_status": by_status},
        "occupancy": {"total_rooms": total_rooms, "by_day": occupancy_series},
        "cancellations": cx_counts,
        "payments": {"by_status": pay_status, "by_method": method},
        "popular_room_types": popular,
    }


def build_dashboard() -> dict:
    today = timezone.localdate()
    lo, hi = _bounds(today, today)
    rooms = Room.objects.filter(is_active=True)
    room_status = {s: 0 for s in Room.Status.values}
    for r in rooms.values("status").annotate(n=Count("id")):
        room_status[r["status"]] = r["n"]
    res = Reservation.objects
    pay = Payment.objects
    gross_today = pay.filter(paid_at__gte=lo, paid_at__lt=hi, status__in=[PaymentStatus.PAID, PaymentStatus.REFUNDED]).aggregate(t=Sum("amount"))["t"]
    month_start = today.replace(day=1)
    mlo, mhi = _bounds(month_start, today)
    gross_month = pay.filter(paid_at__gte=mlo, paid_at__lt=mhi, status__in=[PaymentStatus.PAID, PaymentStatus.REFUNDED]).aggregate(t=Sum("amount"))["t"]
    pay_status = {s: 0 for s in PaymentStatus.values}
    for r in pay.values("status").annotate(n=Count("id")):
        pay_status[r["status"]] = r["n"]
    return {
        "date": today,
        "reservations_total": res.count(),
        "reservations_today": res.filter(created_at__gte=lo, created_at__lt=hi).count(),
        "check_ins_today": res.filter(check_in__check_in_at__gte=lo, check_in__check_in_at__lt=hi).count(),
        "check_outs_today": res.filter(check_out__check_out_at__gte=lo, check_out__check_out_at__lt=hi).count(),
        "rooms": {"total": rooms.count(), **room_status},
        "revenue_today": _money(gross_today),
        "revenue_month": _money(gross_month),
        "payments_by_status": pay_status,
        "pending_refunds": Refund.objects.filter(status__in=[RefundStatus.MANUAL_REQUIRED, RefundStatus.FAILED]).count(),
    }
