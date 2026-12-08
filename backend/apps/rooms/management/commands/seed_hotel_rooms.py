"""Pasang daftar kamar tetap hotel. IDEMPOTEN dan aman dijalankan ulang (juga di production)."""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.rooms.inventory import ALL_ROOM_NUMBERS, DEFAULT_CAPACITY, FIXED_INVENTORY
from apps.rooms.models import Facility, Room, RoomType


def install_fixed_inventory(*, reset_prices=False, keep_others=False):
    """Mengembalikan dict ringkasan. Tidak pernah menghapus data: kamar/tipe lain hanya dinonaktifkan."""
    summary = {"types_created": 0, "rooms_created": 0, "rooms_moved": 0, "deactivated_rooms": 0, "deactivated_types": 0}
    with transaction.atomic():
        keep_types = []
        for name, price, numbers, facilities in FIXED_INVENTORY:
            rt, created = RoomType.objects.get_or_create(
                name=name,
                defaults={
                    "capacity": DEFAULT_CAPACITY, "price_per_night": price,
                    "description": f"Kamar {', '.join(numbers)}. " + ", ".join(f for f, _ in facilities) + ".",
                },
            )
            if created:
                summary["types_created"] += 1
                rt.facilities.set([Facility.objects.get_or_create(name=f, defaults={"icon": i})[0] for f, i in facilities])
            else:
                changed = []
                if rt.status != RoomType.Status.ACTIVE:
                    rt.status = RoomType.Status.ACTIVE
                    changed.append("status")
                if reset_prices and rt.price_per_night != price:
                    rt.price_per_night = price
                    changed.append("price_per_night")
                if changed:
                    rt.save(update_fields=[*changed, "updated_at"])
            keep_types.append(rt.pk)
            for number in numbers:
                room, rcreated = Room.objects.get_or_create(room_number=number, defaults={"room_type": rt})
                if rcreated:
                    summary["rooms_created"] += 1
                    continue
                changed = []
                if room.room_type_id != rt.pk:
                    room.room_type = rt
                    changed.append("room_type")
                    summary["rooms_moved"] += 1
                if not room.is_active:
                    room.is_active = True
                    changed.append("is_active")
                if changed:
                    room.save(update_fields=[*changed, "updated_at"])
        if not keep_others:
            summary["deactivated_rooms"] = (
                Room.objects.filter(is_active=True).exclude(room_number__in=ALL_ROOM_NUMBERS).update(is_active=False)
            )
            summary["deactivated_types"] = (
                RoomType.objects.filter(status=RoomType.Status.ACTIVE).exclude(pk__in=keep_types)
                .update(status=RoomType.Status.INACTIVE)
            )
    return summary


class Command(BaseCommand):
    help = "Pasang kamar tetap hotel (15 kamar, 5 tipe sesuai daftar harga). Idempoten; tidak menghapus apa pun."

    def add_arguments(self, parser):
        parser.add_argument("--reset-prices", action="store_true", help="Kembalikan harga tipe ke harga daftar harga (default: harga yang sudah diubah admin dipertahankan).")
        parser.add_argument("--keep-others", action="store_true", help="Jangan menonaktifkan kamar/tipe di luar daftar tetap.")

    def handle(self, *args, **opts):
        s = install_fixed_inventory(reset_prices=opts["reset_prices"], keep_others=opts["keep_others"])
        self.stdout.write(self.style.SUCCESS(
            f"Kamar tetap terpasang: {len(ALL_ROOM_NUMBERS)} kamar, {len(FIXED_INVENTORY)} tipe. "
            f"Baru: {s['types_created']} tipe, {s['rooms_created']} kamar. Dipindah: {s['rooms_moved']}. "
            f"Dinonaktifkan (di luar daftar): {s['deactivated_rooms']} kamar, {s['deactivated_types']} tipe."
        ))
