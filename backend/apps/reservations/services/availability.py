"""Perhitungan ketersediaan kamar. Availability TIDAK ditentukan dari rooms.status saja."""
from django.db.backends.postgresql.psycopg_any import DateRange
from django.db.models import Count, Exists, OuterRef
from django.utils import timezone

from apps.rooms.models import Room, RoomBlock, RoomType
from apps.rooms.views import with_active_rooms

from ..models import ReservationRoom, ReservationStatus


def stay_range(check_in, check_out):
    return DateRange(check_in, check_out, "[)")


def available_rooms(check_in, check_out, *, now=None, base=None):
    """Kamar yang bebas untuk [check_in, check_out).

    Tidak tersedia jika: kamar/tipenya nonaktif, ada reservasi aktif yang tumpang tindih
    (hold pembayaran yang sudah lewat waktu TIDAK dihitung), ada room_block yang tumpang tindih,
    atau kamar ditandai UNAVAILABLE oleh staf (berlaku untuk semua tanggal sampai dikembalikan ke available).
    Reservasi yang SUDAH memegang kamar itu tidak terpengaruh; resepsionis memindahkannya lewat reassign-room.
    """
    now = now or timezone.now()
    rng = stay_range(check_in, check_out)

    blocking = ReservationRoom.objects.filter(
        room=OuterRef("pk"), is_active=True, stay_range__overlap=rng
    ).exclude(
        reservation__status=ReservationStatus.WAITING_PAYMENT, reservation__hold_expires_at__lte=now
    )
    blocked = RoomBlock.objects.filter(room=OuterRef("pk"), block_range__overlap=rng)

    qs = (Room.objects.all() if base is None else base).filter(
        is_active=True, room_type__status=RoomType.Status.ACTIVE
    )
    qs = qs.annotate(_has_stay=Exists(blocking), _has_block=Exists(blocked)).filter(
        _has_stay=False, _has_block=False
    )
    return qs.exclude(status=Room.Status.UNAVAILABLE)


def availability_by_type(check_in, check_out, guests=1, *, now=None):
    counts = dict(
        available_rooms(check_in, check_out, now=now)
        .values("room_type_id")
        .annotate(n=Count("id"))
        .values_list("room_type_id", "n")
    )
    types = (
        RoomType.objects.filter(status=RoomType.Status.ACTIVE, rooms__is_active=True)
        .distinct()
        .prefetch_related("facilities", "images", with_active_rooms())
        .order_by("price_per_night", "name")
    )
    return [
        {
            "room_type": rt,
            "available_rooms": counts.get(rt.pk, 0),
            "can_accommodate": counts.get(rt.pk, 0) > 0 and rt.capacity * counts.get(rt.pk, 0) >= guests,
        }
        for rt in types
    ]
