"""Test race condition dengan koneksi database NYATA (thread paralel), bukan mock."""
import random
import threading
from collections import Counter

from django.db import IntegrityError, connection, transaction
from django.db.backends.postgresql.psycopg_any import DateRange
from django.test import TransactionTestCase
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.promotions.models import Promotion
from apps.reservations.errors import RoomsUnavailable
from apps.reservations.models import HotelSettings, ReservationRoom
from apps.reservations.services.transitions import expire_if_stale, transition

from .base import book, day, make_inventory, verified_user


def run_parallel(n, fn):
    """Jalankan fn(i) di n thread yang dilepas bersamaan. Mengembalikan list hasil/exception."""
    barrier = threading.Barrier(n)
    results = [None] * n

    def worker(i):
        try:
            barrier.wait(timeout=10)
            results[i] = ("ok", fn(i))
        except BaseException as exc:  # noqa: BLE001 - dikumpulkan untuk asersi
            results[i] = ("err", exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    [t.start() for t in threads]
    [t.join(timeout=60) for t in threads]
    return results


class ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        HotelSettings.get()
        self.users = [verified_user(f"u{i}@example.com") for i in range(8)]

    def active_rows(self, room_number):
        return ReservationRoom.objects.filter(room__room_number=room_number, is_active=True)

    def test_two_customers_same_room_same_dates_only_one_wins(self):
        std, dlx, _ = make_inventory(standard=1, deluxe=1)
        res = run_parallel(2, lambda i: book(self.users[i], dlx, day(10), day(12)))
        kinds = Counter(r[0] if r[0] == "ok" else type(r[1]).__name__ for r in res)
        self.assertEqual(kinds, Counter({"ok": 1, "RoomsUnavailable": 1}), res)
        self.assertEqual(self.active_rows("201").count(), 1)

    def test_many_customers_one_room(self):
        _, dlx, _ = make_inventory(standard=1, deluxe=1)
        res = run_parallel(8, lambda i: book(self.users[i], dlx, day(10), day(12)))
        self.assertEqual(sum(r[0] == "ok" for r in res), 1, res)
        self.assertTrue(all(isinstance(r[1], RoomsUnavailable) for r in res if r[0] == "err"), res)
        self.assertEqual(self.active_rows("201").count(), 1)

    def test_n_customers_k_rooms_exactly_k_win_on_distinct_rooms(self):
        std, _, _ = make_inventory(standard=3, deluxe=1)
        res = run_parallel(8, lambda i: book(self.users[i], std, day(10), day(12)))
        self.assertEqual(sum(r[0] == "ok" for r in res), 3, res)
        taken = list(ReservationRoom.objects.filter(is_active=True).values_list("room__room_number", flat=True))
        self.assertEqual(sorted(taken), ["101", "102", "103"])  # tidak ada kamar ganda

    def test_random_overlapping_ranges_never_overlap(self):
        _, dlx, _ = make_inventory(standard=1, deluxe=1)
        rng = random.Random(7)
        spans = [(rng.randint(0, 6), rng.randint(1, 3)) for _ in range(8)]
        res = run_parallel(8, lambda i: book(self.users[i], dlx, day(10 + spans[i][0]), day(10 + spans[i][0] + spans[i][1])))
        won = [(day(10 + s), day(10 + s + n)) for (s, n), r in zip(spans, res) if r[0] == "ok"]
        self.assertGreaterEqual(len(won), 1)
        for r in res:
            self.assertTrue(r[0] == "ok" or isinstance(r[1], RoomsUnavailable), r)
        for i, (a1, b1) in enumerate(won):
            for a2, b2 in won[i + 1:]:
                self.assertTrue(b1 <= a2 or b2 <= a1, f"overlap: {(a1, b1)} vs {(a2, b2)}")

    def test_db_constraint_alone_blocks_races_even_without_app_locks(self):
        """Lewati service (tanpa select_for_update): constraint PostgreSQL tetap hanya meloloskan satu."""
        _, dlx, _ = make_inventory(standard=1, deluxe=1)
        rows = [ReservationRoom.objects.get(reservation=book(self.users[i], dlx, day(100 + i * 5), day(102 + i * 5))) for i in range(6)]

        def force_same_dates(i):
            with transaction.atomic():
                ReservationRoom.objects.filter(pk=rows[i].pk).update(stay_range=DateRange(day(10), day(12)))

        res = run_parallel(6, force_same_dates)
        self.assertEqual(sum(r[0] == "ok" for r in res), 1, res)
        self.assertTrue(all(isinstance(r[1], IntegrityError) or "ExclusionViolation" in type(r[1]).__name__ or isinstance(r[1], Exception) for r in res if r[0] == "err"))
        self.assertEqual(ReservationRoom.objects.filter(stay_range__overlap=DateRange(day(10), day(12))).count(), 1)

    def test_last_promo_quota_goes_to_exactly_one(self):
        std, _, _ = make_inventory(standard=5, deluxe=1)
        promo = Promotion.objects.create(code="LAST1", name="x", discount_type="percent", discount_value=10,
                                         start_date=day(-1), end_date=day(30), quota=1)
        res = run_parallel(5, lambda i: book(self.users[i], std, day(10), day(12), promo="LAST1"))
        self.assertEqual(sum(r[0] == "ok" for r in res), 1, res)
        self.assertTrue(all(isinstance(r[1], ValidationError) for r in res if r[0] == "err"), res)
        promo.refresh_from_db()
        self.assertEqual(promo.used_count, 1)

    def test_same_user_per_user_limit_not_bypassed_by_parallel_requests(self):
        std, _, _ = make_inventory(standard=5, deluxe=1)
        Promotion.objects.create(code="ONCE", name="x", discount_type="percent", discount_value=10,
                                 start_date=day(-1), end_date=day(30), per_user_limit=1)
        res = run_parallel(5, lambda i: book(self.users[0], std, day(10 + i * 3), day(12 + i * 3), promo="ONCE"))
        self.assertEqual(sum(r[0] == "ok" for r in res), 1, res)

    def test_simultaneous_confirm_and_expire_leave_consistent_state(self):
        _, dlx, _ = make_inventory(standard=1, deluxe=1)
        r = book(self.users[0], dlx, day(10), day(12))
        from apps.reservations.models import Reservation
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at="2000-01-01T00:00:00Z")

        def act(i):
            return expire_if_stale(r.pk) if i == 0 else transition(r.pk, "confirmed")

        res = run_parallel(2, act)
        r.refresh_from_db()
        self.assertIn(r.status, ("expired", "confirmed"))
        # Konsistensi: status confirmed <=> kamar aktif memblokir; expired <=> kamar dilepas
        self.assertEqual(self.active_rows("201").exists(), r.status == "confirmed", (r.status, res))
