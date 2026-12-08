from django.db import transaction
from rest_framework import status as http

from apps.rooms.models import Room

from ..errors import OperationError
from . import audit

S = Room.Status
# Staf (resepsionis DAN admin) hanya mengatur ketersediaan: available <-> unavailable.
# 'cleaning' hanya muncul otomatis setelah check-out dan hanya bisa diakhiri (-> available) atau ditandai unavailable.
# 'occupied' hanya berubah lewat check-in/check-out.
ALLOWED_MOVES = {
    (S.AVAILABLE, S.UNAVAILABLE),
    (S.UNAVAILABLE, S.AVAILABLE),
    (S.CLEANING, S.AVAILABLE),
    (S.CLEANING, S.UNAVAILABLE),
}
SETTABLE = {S.AVAILABLE, S.UNAVAILABLE}


def set_room_status(room_id, to_status, *, actor):
    if to_status not in SETTABLE:
        raise OperationError("invalid_status", "Status kamar hanya boleh 'available' atau 'unavailable'.", http_status=http.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        room = Room.objects.select_for_update().filter(pk=room_id, is_active=True).first()
        if room is None:
            raise OperationError("room_not_found", "Kamar tidak ditemukan.", http_status=http.HTTP_404_NOT_FOUND)
        if room.status == to_status:
            return room
        if room.status == S.OCCUPIED:
            raise OperationError("room_occupied", "Kamar yang sedang ditempati hanya berubah lewat check-out.")
        if (room.status, to_status) not in ALLOWED_MOVES:
            raise OperationError("invalid_room_transition", f"Status kamar tidak dapat diubah dari '{room.status}' ke '{to_status}'.")
        before = room.status
        room.status = to_status
        room.save(update_fields=["status", "updated_at"])
        audit.record(actor, "room_status", "room", room.pk, room=room.room_number, **{"from": before, "to": to_status})
        return room
