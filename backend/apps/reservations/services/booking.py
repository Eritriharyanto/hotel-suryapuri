import logging
import secrets
from collections import Counter
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.notifications import events as notif
from apps.promotions.models import Promotion
from apps.rooms.models import Room, RoomType

from ..errors import EmailNotVerified, RoomsUnavailable
from ..models import (
    CancellationPolicy,
    HotelSettings,
    PromotionUsage,
    Reservation,
    ReservationRoom,
    ReservationStatus,
    ReservationStatusHistory,
)
from . import pricing, promo
from .availability import available_rooms, stay_range
from .stay import validate_stay
from .transitions import expire_if_stale

logger = logging.getLogger("reservations.events")
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # tanpa karakter ambigu (0/O, 1/I/L)


def new_reservation_code():
    while True:
        code = "HTL-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
        if not Reservation.objects.filter(reservation_code=code).exists():
            return code


def _load_types(items, hotel_settings):
    """items: [{"room_type": id, "quantity": n}] -> ({id: RoomType}, Counter(id -> qty))."""
    qty = Counter()
    for item in items:
        qty[item["room_type"]] += item["quantity"]
    if not qty:
        raise ValidationError({"items": ["Pilih minimal satu kamar."]})
    if sum(qty.values()) > hotel_settings.max_rooms_per_booking:
        raise ValidationError({"items": [f"Maksimal {hotel_settings.max_rooms_per_booking} kamar per reservasi."]})
    types = {rt.pk: rt for rt in RoomType.objects.filter(pk__in=qty, status=RoomType.Status.ACTIVE)}
    missing = set(qty) - set(types)
    if missing:
        raise ValidationError({"items": ["Tipe kamar tidak ditemukan atau tidak aktif."]})
    return types, qty


def _distribute_guests(capacities, guest_count):
    """Bagi tamu ke kamar: minimal 1 per kamar, tidak melebihi kapasitas. None jika tidak muat."""
    if guest_count < len(capacities) or guest_count > sum(capacities):
        return None
    alloc = [1] * len(capacities)
    remaining = guest_count - len(capacities)
    for i, cap in enumerate(capacities):
        add = min(cap - 1, remaining)
        alloc[i] += add
        remaining -= add
    return alloc


def _check_capacity(types, qty, guest_count):
    capacities = [types[tid].capacity for tid, q in qty.items() for _ in range(q)]
    if guest_count < len(capacities):
        raise ValidationError({"guest_count": ["Jumlah tamu lebih sedikit dari jumlah kamar (minimal 1 tamu per kamar)."]})
    if guest_count > sum(capacities):
        raise ValidationError({"guest_count": ["Jumlah tamu melebihi kapasitas kamar yang dipilih."]})
    return capacities


def _lines(types, qty, nights):
    return [pricing.Line(types[tid], q, types[tid].price_per_night, nights) for tid, q in qty.items()]


def build_quote(*, user, check_in, check_out, guest_count, items, promo_code=None, now=None):
    """Pratinjau harga + cek ketersediaan, tanpa menahan kamar. Harga SELALU dari backend."""
    now = now or timezone.now()
    cfg = HotelSettings.get()
    nights = validate_stay(check_in, check_out, guest_count, cfg, now=now)
    types, qty = _load_types(items, cfg)
    _check_capacity(types, qty, guest_count)

    free = Counter(
        available_rooms(check_in, check_out, now=now).filter(room_type_id__in=qty).values_list("room_type_id", flat=True)
    )
    for tid, q in qty.items():
        if free[tid] < q:
            raise RoomsUnavailable(f"Kamar '{types[tid].name}' tidak cukup tersedia untuk tanggal tersebut.")

    lines = _lines(types, qty, nights)
    promotion = None
    if promo_code:
        promotion = promo.find_for_quote(promo_code, user, pricing.subtotal_of(lines), now=now)
    return pricing.calculate(nights=nights, lines=lines, hotel_settings=cfg, promotion=promotion)


def create_reservation(
    *, user, idempotency_key, check_in, check_out, guest_count, items,
    promo_code=None, guest_name=None, guest_email=None, guest_phone=None, notes="", now=None,
):
    """Buat reservasi (status waiting_payment) dan tahan kamar. Mengembalikan (reservation, created)."""
    if not user.email_verified:
        raise EmailNotVerified()
    existing = Reservation.objects.filter(user=user, idempotency_key=idempotency_key).first()
    if existing:
        return existing, False

    now = now or timezone.now()
    cfg = HotelSettings.get()
    nights = validate_stay(check_in, check_out, guest_count, cfg, now=now)
    types, qty = _load_types(items, cfg)
    capacities = _check_capacity(types, qty, guest_count)

    try:
        with transaction.atomic():
            reservation = _create_locked(
                user=user, idempotency_key=idempotency_key, check_in=check_in, check_out=check_out,
                nights=nights, guest_count=guest_count, types=types, qty=qty, capacities=capacities,
                promo_code=promo_code, cfg=cfg, now=now, notes=notes,
                guest_name=guest_name or user.name, guest_email=guest_email or user.email,
                guest_phone=guest_phone if guest_phone is not None else user.phone,
            )
    except IntegrityError:
        # Request ganda bersamaan dengan Idempotency-Key yang sama: ambil pemenangnya.
        existing = Reservation.objects.filter(user=user, idempotency_key=idempotency_key).first()
        if existing:
            return existing, False
        raise
    return reservation, True


def _sweep_expired_holds(room_ids, now):
    """Hold yang sudah lewat waktu tetapi belum disapu job tidak boleh menghalangi booking baru."""
    stale_ids = list(
        Reservation.objects.filter(
            status=ReservationStatus.WAITING_PAYMENT, hold_expires_at__lte=now,
            reservation_rooms__room_id__in=room_ids, reservation_rooms__is_active=True,
        ).values_list("id", flat=True).distinct()
    )
    for rid in stale_ids:
        expire_if_stale(rid, now=now)


def _create_locked(*, user, idempotency_key, check_in, check_out, nights, guest_count, types, qty,
                   capacities, promo_code, cfg, now, notes, guest_name, guest_email, guest_phone):
    # LAPISAN 1 anti double booking: kunci semua kamar aktif dari tipe yang diminta, urut id
    # (urutan tetap => tidak deadlock). Booking lain untuk tipe yang sama menunggu di sini.
    locked = list(
        Room.objects.select_for_update().filter(room_type_id__in=qty, is_active=True).order_by("id")
    )
    locked_ids = [r.pk for r in locked]
    _sweep_expired_holds(locked_ids, now)

    free = list(
        available_rooms(check_in, check_out, now=now, base=Room.objects.filter(pk__in=locked_ids))
        .order_by("room_number")
    )
    chosen = []
    for tid, q in qty.items():
        candidates = [r for r in free if r.room_type_id == tid]
        if len(candidates) < q:
            raise RoomsUnavailable()
        chosen += candidates[:q]

    lines = _lines(types, qty, nights)
    promotion = None
    if promo_code:
        promotion = promo.claim(promo_code, user, pricing.subtotal_of(lines), now=now)
    quote = pricing.calculate(nights=nights, lines=lines, hotel_settings=cfg, promotion=promotion)

    reservation = Reservation.objects.create(
        reservation_code=new_reservation_code(), user=user, guest_name=guest_name, guest_email=guest_email,
        guest_phone=guest_phone, check_in_date=check_in, check_out_date=check_out, nights=nights,
        guest_count=guest_count, promotion=promotion, subtotal=quote.subtotal, discount=quote.discount,
        tax=quote.tax, service_charge=quote.service_charge, total_price=quote.total,
        tax_rate=quote.tax_rate, service_rate=quote.service_rate,
        policy_snapshot=CancellationPolicy.get_default().snapshot(),
        status=ReservationStatus.WAITING_PAYMENT, hold_expires_at=now + timedelta(minutes=cfg.hold_minutes),
        idempotency_key=idempotency_key, notes=notes,
    )

    guests = _distribute_guests(capacities, guest_count)
    rng = stay_range(check_in, check_out)
    rows = [
        ReservationRoom(
            reservation=reservation, room=room, stay_range=rng, is_active=True, guests=g,
            price_per_night=room.room_type.price_per_night,
            subtotal=pricing.money(room.room_type.price_per_night * nights),
        )
        for room, g in zip(chosen, guests)
    ]
    try:
        # LAPISAN 2: exclusion constraint PostgreSQL menolak jika lapisan 1 pernah bocor.
        with transaction.atomic():
            ReservationRoom.objects.bulk_create(rows)
    except IntegrityError:
        raise RoomsUnavailable()

    if promotion:
        PromotionUsage.objects.create(promotion=promotion, user=user, reservation=reservation)
    ReservationStatusHistory.objects.create(
        reservation=reservation, from_status="", to_status=ReservationStatus.WAITING_PAYMENT, actor=user
    )
    notif.reservation_created(reservation)  # satu transaksi dengan reservasi: ada jika dan hanya jika reservasi tersimpan
    logger.info("reservation_created reservation=%s user=%s rooms=%d total=%s", reservation.pk, user.pk, len(rows), quote.total)
    return reservation
