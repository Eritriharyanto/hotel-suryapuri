from decimal import Decimal
from io import StringIO

from django.core.management import call_command

from apps.accounts.tests.base import AuthTestCase
from apps.reservations.errors import RoomsUnavailable
from apps.reservations.services.availability import availability_by_type
from apps.reservations.tests.base import ResvTestCase, book, day, verified_user
from apps.rooms.inventory import ALL_ROOM_NUMBERS, FIXED_INVENTORY
from apps.rooms.models import Room, RoomType

PRICE_LIST = {  # sesuai gambar daftar harga (HARGA NORMAL)
    "1": 180000, "2": 180000, "3": 180000, "5": 150000, "7": 150000, "9": 200000, "16": 200000,
    "11": 285000, "12": 285000, "14": 285000, "15": 285000, "10": 115000, "17": 115000, "18": 115000, "19": 115000,
}


def seed(*args):
    out = StringIO()
    call_command("seed_hotel_rooms", *args, stdout=out)
    return out.getvalue()


class FixedInventoryTests(AuthTestCase):
    def test_installs_exactly_the_rooms_on_the_price_list(self):
        seed()
        self.assertEqual(set(Room.objects.values_list("room_number", flat=True)), set(PRICE_LIST))
        self.assertEqual(Room.objects.count(), 15)
        self.assertEqual(RoomType.objects.count(), 5)
        for number, price in PRICE_LIST.items():
            self.assertEqual(Room.objects.get(room_number=number).room_type.price_per_night, Decimal(price), number)
        feats = {t.name: {f.name for f in t.facilities.all()} for t in RoomType.objects.all()}
        self.assertEqual(feats["Ekonomi (Kipas)"], {"Kamar Mandi Luar", "Kipas"})
        self.assertEqual(feats["AC + TV + Air Panas"], {"AC", "Kamar Mandi Dalam", "TV", "Air Panas"})
        self.assertEqual(len(ALL_ROOM_NUMBERS), 15)
        self.assertEqual(len(FIXED_INVENTORY), 5)

    def test_idempotent_and_keeps_admin_price_edits(self):
        seed()
        RoomType.objects.filter(name="AC Standar").update(price_per_night=190000)
        Room.objects.filter(room_number="1").update(status="unavailable")
        out = seed()
        self.assertIn("Baru: 0 tipe, 0 kamar", out)
        self.assertEqual(Room.objects.count(), 15)
        self.assertEqual(RoomType.objects.get(name="AC Standar").price_per_night, Decimal(190000))
        self.assertEqual(Room.objects.get(room_number="1").status, "unavailable")  # tidak direset
        seed("--reset-prices")
        self.assertEqual(RoomType.objects.get(name="AC Standar").price_per_night, Decimal(180000))

    def test_other_rooms_are_deactivated_not_deleted(self):
        old = RoomType.objects.create(name="Standard", capacity=2, price_per_night=1)
        Room.objects.create(room_number="101", room_type=old)
        seed()
        self.assertTrue(Room.objects.filter(room_number="101", is_active=False).exists())
        old.refresh_from_db()
        self.assertEqual(old.status, "inactive")
        seed("--keep-others")  # tidak mengaktifkan ulang atau menghapus
        self.assertTrue(Room.objects.filter(room_number="101").exists())

    def test_public_api_lists_room_numbers_per_type(self):
        seed()
        rows = {r["name"]: r for r in self.client.get("/api/rooms/").json()["results"]}
        self.assertEqual(rows["AC + TV + Air Panas"]["room_numbers"], ["11", "12", "14", "15"])
        self.assertEqual(rows["AC + TV"]["room_numbers"], ["9", "16"])  # urut angka, bukan teks ("16" < "9")
        self.assertEqual(rows["AC Hemat"]["room_numbers"], ["5", "7"])


class SoldOutTests(ResvTestCase):
    """Bila semua kamar sebuah tipe terpesan di tanggal itu, tipe tampil TIDAK TERSEDIA dan tidak bisa dipesan."""

    def test_type_becomes_unavailable_when_all_its_rooms_are_booked(self):
        seed()
        hemat = RoomType.objects.get(name="AC Hemat")  # kamar 5 dan 7
        book(self.user, hemat, day(40), day(42), qty=2, guests=2)
        by_name = {r["room_type"].name: r for r in availability_by_type(day(40), day(42), guests=2)}
        self.assertEqual(by_name["AC Hemat"]["available_rooms"], 0)
        self.assertFalse(by_name["AC Hemat"]["can_accommodate"])
        self.assertGreater(by_name["AC Standar"]["available_rooms"], 0)  # tipe lain tidak ikut habis
        with self.assertRaises(RoomsUnavailable):
            book(verified_user("lain@example.com"), hemat, day(41), day(43))
        # tanggal setelah check-out tersedia lagi
        again = {r["room_type"].name: r for r in availability_by_type(day(42), day(44), guests=2)}
        self.assertEqual(again["AC Hemat"]["available_rooms"], 2)

    def test_one_room_left_still_shows_available(self):
        seed()
        hemat = RoomType.objects.get(name="AC Hemat")
        book(self.user, hemat, day(40), day(42), qty=1, guests=1)
        by_name = {r["room_type"].name: r for r in availability_by_type(day(40), day(42), guests=2)}
        self.assertEqual(by_name["AC Hemat"]["available_rooms"], 1)
        self.assertTrue(by_name["AC Hemat"]["can_accommodate"])
