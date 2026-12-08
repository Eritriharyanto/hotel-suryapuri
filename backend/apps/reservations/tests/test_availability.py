from django.db.backends.postgresql.psycopg_any import DateRange
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.reservations.models import ReservationRoom, ReservationStatus as S
from apps.reservations.services.availability import availability_by_type, available_rooms
from apps.reservations.services.transitions import transition
from apps.rooms.models import Room, RoomBlock

from .base import ResvTestCase, book, day


def free_numbers(a, b):
    return sorted(available_rooms(a, b).values_list("room_number", flat=True))


class AvailabilityTests(ResvTestCase):
    def test_overlap_rejected_but_back_to_back_allowed(self):
        # Contoh dari Phase 1: A 10-12, B 11-13 bentrok; 12-14 boleh (check-out = kamar bebas kembali).
        book(self.user, self.dlx, day(10), day(12))  # satu-satunya kamar deluxe
        self.assertNotIn("201", free_numbers(day(11), day(13)))
        self.assertIn("201", free_numbers(day(12), day(14)))
        self.assertIn("201", free_numbers(day(8), day(10)))
        self.assertNotIn("201", free_numbers(day(9), day(11)))   # tumpang tindih di awal
        self.assertNotIn("201", free_numbers(day(10), day(12)))  # persis sama
        self.assertNotIn("201", free_numbers(day(9), day(13)))   # membungkus

    def test_room_status_does_not_decide_future_availability(self):
        Room.objects.filter(room_number="201").update(status=Room.Status.OCCUPIED)
        self.assertIn("201", free_numbers(day(30), day(31)))

    def test_room_blocks_and_inactive_rooms(self):
        room = Room.objects.get(room_number="101")
        RoomBlock.objects.create(room=room, block_range=DateRange(day(5), day(8)), reason="renovasi")
        self.assertNotIn("101", free_numbers(day(6), day(7)))
        self.assertIn("101", free_numbers(day(8), day(9)))
        Room.objects.filter(room_number="102").update(is_active=False)
        self.assertNotIn("102", free_numbers(day(20), day(21)))

    def test_unavailable_room_is_excluded_for_every_date_until_restored(self):
        Room.objects.filter(room_number="102").update(status=Room.Status.UNAVAILABLE)
        for offset in (0, 3, 40):  # hari ini maupun tanggal mendatang
            self.assertNotIn("102", free_numbers(day(offset), day(offset + 1)))
        self.assertIn("101", free_numbers(day(3), day(4)))
        Room.objects.filter(room_number="102").update(status=Room.Status.AVAILABLE)
        self.assertIn("102", free_numbers(day(3), day(4)))

    def test_cleaning_room_is_still_bookable_for_future_dates(self):
        Room.objects.filter(room_number="102").update(status=Room.Status.CLEANING)
        self.assertIn("102", free_numbers(day(3), day(4)))

    def test_expired_hold_does_not_block_even_before_sweep(self):
        r = book(self.user, self.dlx, day(10), day(12))
        type(r).objects.filter(pk=r.pk).update(hold_expires_at=timezone.now() - timezone.timedelta(minutes=1))
        self.assertIn("201", free_numbers(day(10), day(12)))

    def test_inactive_reservation_frees_room(self):
        r = book(self.user, self.dlx, day(10), day(12))
        transition(r.pk, S.CANCELLED, actor=self.user)
        self.assertIn("201", free_numbers(day(10), day(12)))

    def test_availability_by_type_counts(self):
        book(self.user, self.std, day(10), day(12))
        by_type = {r["room_type"].name: r for r in availability_by_type(day(10), day(12), guests=4)}
        self.assertEqual(by_type["Standard"]["available_rooms"], 1)
        self.assertEqual(by_type["Deluxe"]["available_rooms"], 1)
        self.assertFalse(by_type["Standard"]["can_accommodate"])  # 1 kamar x 2 < 4 tamu

    def test_db_exclusion_constraint_is_the_last_line_of_defense(self):
        r = book(self.user, self.dlx, day(10), day(12))
        rr = ReservationRoom.objects.get(reservation=r)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReservationRoom.objects.create(
                reservation=r, room=rr.room, stay_range=DateRange(day(11), day(13)), is_active=True,
                guests=1, price_per_night=1, subtotal=1,
            )
        # baris tidak aktif tidak dibatasi; rentang berurutan diizinkan
        ReservationRoom.objects.create(
            reservation=r, room=rr.room, stay_range=DateRange(day(12), day(14)), is_active=True,
            guests=1, price_per_night=1, subtotal=1,
        )

    def test_availability_endpoint(self):
        book(self.user, self.dlx, day(10), day(12))
        resp = self.client.get(f"/api/rooms/availability/?check_in_date={day(10)}&check_out_date={day(12)}&guests=2")
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["nights"], 2)
        by_name = {r["room_type"]["name"]: r for r in data["results"]}
        self.assertEqual(set(by_name), {"Standard", "Deluxe"})
        self.assertEqual(by_name["Deluxe"]["available_rooms"], 0)  # terjual habis, tetap tampil
        self.assertFalse(by_name["Deluxe"]["can_accommodate"])
        self.assertEqual(by_name["Standard"]["available_rooms"], 2)
        bad = self.client.get(f"/api/rooms/availability/?check_in_date={day(12)}&check_out_date={day(10)}")
        self.assertEqual(bad.status_code, 400)
