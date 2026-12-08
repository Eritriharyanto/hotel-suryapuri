"""Check-in, check-out, tidak datang, dan pindah kamar.
Urutan kunci global: payment -> room -> reservation (sama dengan webhook, pembatalan, dan booking)."""
import logging
import re

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status as http
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role
from apps.payments.models import Payment, PaymentStatus
from apps.reservations.models import Reservation, ReservationRoom, ReservationStatus as RS
from apps.reservations.services.transitions import transition
from apps.rooms.models import Room, RoomBlock

from .. import crypto
from ..errors import OperationError
from ..models import CheckIn, CheckOut, IdentityType
from . import audit

logger = logging.getLogger("operations.events")
ID_RE = re.compile(r"^[A-Za-z0-9]{5,32}$")


def normalize_identity(number: str) -> str:
    cleaned = re.sub(r"[\s\-.]", "", number or "")
    if not ID_RE.match(cleaned):
        raise ValidationError({"identity_number": ["Nomor identitas harus 5-32 huruf/angka."]})
    return cleaned


def _lock_reservation_rooms(reservation_id, *, only_active=True):
    links = ReservationRoom.objects.filter(reservation_id=reservation_id)
    if only_active:
        links = links.filter(is_active=True)
    return list(Room.objects.select_for_update().filter(pk__in=links.values("room_id")).order_by("id"))


def _get(reservation_id):
    r = Reservation.objects.filter(pk=reservation_id).first()
    if r is None:
        raise OperationError("reservation_not_found", "Reservasi tidak ditemukan.", http_status=http.HTTP_404_NOT_FOUND)
    return r


def check_in(reservation_id, *, actor, identity_type, identity_number, notes="", override_reason="", now=None):
    now = now or timezone.now()
    today = timezone.localdate(now)
    if identity_type not in IdentityType.values:
        raise ValidationError({"identity_type": ["Jenis identitas tidak valid."]})
    number = normalize_identity(identity_number)
    _get(reservation_id)

    with transaction.atomic():
        payments = list(Payment.objects.select_for_update().filter(reservation_id=reservation_id).order_by("id"))
        rooms = _lock_reservation_rooms(reservation_id)
        r = Reservation.objects.select_for_update().get(pk=reservation_id)

        if r.status == RS.CHECKED_IN:
            raise OperationError("already_checked_in", "Tamu ini sudah check-in.")
        if r.status == RS.WAITING_PAYMENT:
            raise OperationError("not_paid", "Reservasi belum dibayar.")
        if r.status != RS.CONFIRMED:
            raise OperationError("invalid_status", f"Reservasi berstatus '{r.status}' dan tidak dapat check-in.")
        if not any(p.status == PaymentStatus.PAID and p.amount >= r.total_price for p in payments):
            raise OperationError("not_paid", "Pembayaran lunas yang terverifikasi tidak ditemukan untuk reservasi ini.")

        if today >= r.check_out_date:
            raise OperationError("stay_ended", "Tanggal menginap sudah lewat; reservasi tidak dapat check-in.")
        early = today < r.check_in_date
        if early:
            if actor.role != Role.ADMIN:
                raise OperationError("early_checkin_requires_admin", "Check-in lebih awal dari tanggal reservasi harus disetujui admin.",
                                     http_status=http.HTTP_403_FORBIDDEN)
            if not override_reason.strip():
                raise ValidationError({"override_reason": ["Alasan override wajib diisi untuk check-in lebih awal."]})

        not_ready = [rm.room_number for rm in rooms if rm.status != Room.Status.AVAILABLE or not rm.is_active]
        if not_ready:
            raise OperationError("room_not_ready", f"Kamar belum siap (bukan berstatus available): {', '.join(not_ready)}. "
                                 "Selesaikan pembersihan atau pindahkan tamu ke kamar lain.")

        transition(r.pk, RS.CHECKED_IN, actor=actor, reason="check_in", now=now)
        Room.objects.filter(pk__in=[rm.pk for rm in rooms]).update(status=Room.Status.OCCUPIED)
        record = CheckIn.objects.create(
            reservation=r, receptionist=actor, check_in_at=now, identity_type=identity_type,
            identity_number_encrypted=crypto.encrypt(number), identity_last4=number[-4:], notes=notes[:1000],
            early_override_reason=override_reason.strip()[:200] if early else "",
        )
        audit.record(actor, "check_in", "reservation", r.pk, code=r.reservation_code, rooms=[x.room_number for x in rooms],
                     early_override=early)
        logger.info("check_in reservation=%s actor=%s early=%s", r.pk, actor.pk, early)
        return record


def check_out(reservation_id, *, actor, notes="", now=None):
    now = now or timezone.now()
    _get(reservation_id)
    with transaction.atomic():
        rooms = _lock_reservation_rooms(reservation_id, only_active=False)
        r = Reservation.objects.select_for_update().get(pk=reservation_id)
        if r.status == RS.CHECKED_OUT:
            raise OperationError("already_checked_out", "Tamu ini sudah check-out.")
        if r.status != RS.CHECKED_IN:
            raise OperationError("invalid_status", f"Reservasi berstatus '{r.status}'; hanya tamu yang sedang menginap yang dapat check-out.")
        transition(r.pk, RS.CHECKED_OUT, actor=actor, reason="check_out", now=now)  # melepas rentang kamar (is_active=false)
        Room.objects.filter(pk__in=[rm.pk for rm in rooms]).update(status=Room.Status.CLEANING)
        record = CheckOut.objects.create(reservation=r, receptionist=actor, check_out_at=now, notes=notes[:1000])
        audit.record(actor, "check_out", "reservation", r.pk, code=r.reservation_code, rooms=[x.room_number for x in rooms],
                     early=timezone.localdate(now) < r.check_out_date)
        logger.info("check_out reservation=%s actor=%s", r.pk, actor.pk)
        return record


def mark_no_show(reservation_id, *, actor, now=None):
    """Tamu terkonfirmasi tidak datang. Hanya boleh SETELAH tanggal check-in terlewat. Tidak ada refund (kebijakan: 0% saat no-show)."""
    now = now or timezone.now()
    today = timezone.localdate(now)
    _get(reservation_id)
    with transaction.atomic():
        list(Payment.objects.select_for_update().filter(reservation_id=reservation_id).order_by("id"))
        r = Reservation.objects.select_for_update().get(pk=reservation_id)
        if r.status != RS.CONFIRMED:
            raise OperationError("invalid_status", f"Reservasi berstatus '{r.status}'; hanya reservasi terkonfirmasi yang dapat ditandai tidak datang.")
        if today <= r.check_in_date:
            raise OperationError("too_early", "Tamu baru dapat ditandai tidak datang setelah tanggal check-in terlewat.")
        transition(r.pk, RS.NO_SHOW, actor=actor, reason="no_show", now=now)
        audit.record(actor, "no_show", "reservation", r.pk, code=r.reservation_code)
        return r


def reassign_room(reservation_id, *, actor, from_room_id, to_room_id, reason="", now=None):
    """Pindahkan tamu ke kamar lain bertipe SAMA (harga snapshot tidak berubah)."""
    now = now or timezone.now()
    today = timezone.localdate(now)
    if from_room_id == to_room_id:
        raise ValidationError({"to_room": ["Kamar tujuan sama dengan kamar asal."]})
    _get(reservation_id)
    with transaction.atomic():
        locked = {rm.pk: rm for rm in Room.objects.select_for_update().filter(pk__in=[from_room_id, to_room_id]).order_by("id")}
        r = Reservation.objects.select_for_update().get(pk=reservation_id)
        if r.status not in (RS.CONFIRMED, RS.CHECKED_IN):
            raise OperationError("invalid_status", "Kamar hanya dapat dipindah untuk reservasi terkonfirmasi atau yang sedang menginap.")
        src, dst = locked.get(from_room_id), locked.get(to_room_id)
        if dst is None or src is None:
            raise OperationError("room_not_found", "Kamar tidak ditemukan.", http_status=http.HTTP_404_NOT_FOUND)
        link = ReservationRoom.objects.select_for_update().filter(reservation=r, room=src, is_active=True).first()
        if link is None:
            raise OperationError("room_not_in_reservation", "Kamar asal bukan bagian dari reservasi ini.")
        if dst.room_type_id != src.room_type_id:
            raise OperationError("room_type_mismatch", "Kamar tujuan harus bertipe sama dengan kamar asal.")
        if not dst.is_active or dst.status == Room.Status.UNAVAILABLE:
            raise OperationError("room_not_ready", "Kamar tujuan tidak aktif atau sedang tidak tersedia.")
        if r.status == RS.CHECKED_IN and dst.status != Room.Status.AVAILABLE:
            raise OperationError("room_not_ready", "Kamar tujuan harus berstatus available untuk memindahkan tamu yang sedang menginap.")

        remaining = link.stay_range
        if r.status == RS.CHECKED_IN and today > r.check_in_date:
            remaining = type(link.stay_range)(today, link.stay_range.upper)  # hanya malam yang tersisa yang perlu bebas
        if RoomBlock.objects.filter(room=dst, block_range__overlap=remaining).exists():
            raise OperationError("room_blocked", "Kamar tujuan diblokir pada tanggal menginap.")
        try:
            with transaction.atomic():
                link.room = dst
                link.save(update_fields=["room"])
        except IntegrityError:
            raise OperationError("room_unavailable", "Kamar tujuan sudah dipakai reservasi lain pada tanggal tersebut.")

        if r.status == RS.CHECKED_IN:
            Room.objects.filter(pk=src.pk).update(status=Room.Status.CLEANING)
            Room.objects.filter(pk=dst.pk).update(status=Room.Status.OCCUPIED)
        audit.record(actor, "reassign_room", "reservation", r.pk, code=r.reservation_code,
                     from_room=src.room_number, to_room=dst.room_number, reason=reason[:200])
        return r
