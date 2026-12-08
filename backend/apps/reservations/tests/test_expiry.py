from datetime import timedelta

from django.utils import timezone

from apps.promotions.models import Promotion
from apps.reservations.models import Reservation, ReservationRoom
from apps.reservations.services.availability import available_rooms
from apps.reservations.services.transitions import transition
from apps.reservations.tasks import expire_stale_holds

from .base import ResvTestCase, book, day
from .test_booking import promo


class ExpiryTaskTests(ResvTestCase):
    def age(self, r, minutes=5):
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at=timezone.now() - timedelta(minutes=minutes))

    def test_expires_only_stale_waiting_reservations_and_frees_rooms(self):
        stale = book(self.user, self.dlx, day(10), day(12))
        fresh = book(self.user, self.std, day(10), day(12))
        paid = book(self.user, self.std, day(10), day(12))
        transition(paid.pk, "confirmed")
        self.age(stale)
        self.age(paid)  # sudah confirmed: tidak boleh disentuh
        self.assertEqual(expire_stale_holds(), 1)
        for r, expected in ((stale, "expired"), (fresh, "waiting_payment"), (paid, "confirmed")):
            r.refresh_from_db()
            self.assertEqual(r.status, expected)
        self.assertFalse(ReservationRoom.objects.get(reservation=stale).is_active)
        self.assertTrue(available_rooms(day(10), day(12)).filter(room_number="201").exists())

    def test_idempotent_second_run(self):
        r = book(self.user, self.dlx, day(10), day(12))
        self.age(r)
        self.assertEqual(expire_stale_holds(), 1)
        self.assertEqual(expire_stale_holds(), 0)

    def test_releases_promo_quota(self):
        p = promo(quota=5)
        r = book(self.user, self.std, day(10), day(12), promo="HEMAT10")
        p.refresh_from_db(); self.assertEqual(p.used_count, 1)
        self.age(r)
        expire_stale_holds()
        p.refresh_from_db(); self.assertEqual(p.used_count, 0)
