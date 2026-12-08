from datetime import datetime, time, timedelta
from decimal import Decimal as D

from django.utils import timezone

from apps.reservations.errors import CancellationNotAllowed
from apps.reservations.models import CancellationPolicy, Reservation, ReservationStatus as S
from apps.reservations.services import cancellation
from apps.reservations.services.transitions import transition

from .base import ResvTestCase, book, day


def at(date, hour=10):
    return timezone.make_aware(datetime.combine(date, time(hour, 0)))


class CancellationTests(ResvTestCase):
    def confirmed(self, check_in):
        r = book(self.user, self.std, check_in, check_in + timedelta(days=2))
        transition(r.pk, S.CONFIRMED)
        return Reservation.objects.get(pk=r.pk)

    def test_refund_tiers_follow_policy(self):
        r = self.confirmed(day(30))
        total = r.total_price
        # check-in 14:00 pada day(30)
        cases = [
            (at(day(30) - timedelta(days=10)), D("100.00")),  # >= 168 jam
            (at(day(30) - timedelta(days=5)), D("50.00")),    # 72..168 jam
            (at(day(30) - timedelta(days=1)), D("0.00")),     # < 72 jam
        ]
        for now, pct in cases:
            with self.subTest(pct=pct):
                d = cancellation.evaluate(r, now=now)
                self.assertTrue(d.allowed)
                self.assertEqual(d.refund_percent, pct)
                self.assertEqual(d.refund_amount, (total * pct / 100).quantize(D("1")))

    def test_waiting_payment_has_no_refund(self):
        r = book(self.user, self.std, day(30), day(32))
        d = cancellation.evaluate(r)
        self.assertTrue(d.allowed)
        self.assertEqual(d.refund_amount, D("0"))

    def test_not_allowed_after_deadline_and_wrong_status(self):
        r = self.confirmed(day(30))
        policy = r.policy_snapshot
        policy["min_hours_to_cancel"] = 24
        Reservation.objects.filter(pk=r.pk).update(policy_snapshot=policy)
        r.refresh_from_db()
        self.assertFalse(cancellation.evaluate(r, now=at(day(29), 20)).allowed)
        with self.assertRaises(CancellationNotAllowed):
            cancellation.cancel_reservation(r.pk, actor=self.user, now=at(day(29), 20))
        transition(r.pk, S.CHECKED_IN)
        self.assertFalse(cancellation.evaluate(Reservation.objects.get(pk=r.pk)).allowed)

    def test_policy_is_snapshotted_so_later_changes_do_not_apply(self):
        r = self.confirmed(day(30))
        pol = CancellationPolicy.get_default()
        pol.rules.all().update(refund_percent=0)
        d = cancellation.evaluate(r, now=at(day(30) - timedelta(days=10)))
        self.assertEqual(d.refund_percent, D("100.00"))

    def test_cancel_changes_status_and_releases_room(self):
        r = self.confirmed(day(30))
        d = cancellation.cancel_reservation(r.pk, actor=self.user, reason="berubah rencana", now=at(day(10)))
        r.refresh_from_db()
        self.assertEqual((r.status, r.cancel_reason), (S.CANCELLED, "berubah rencana"))
        self.assertEqual(d.refund_percent, D("100.00"))
        with self.assertRaises(CancellationNotAllowed):
            cancellation.cancel_reservation(r.pk, actor=self.user)  # sudah cancelled
        book(self.user, self.std, day(30), day(32), qty=2, guests=2)  # kamar kembali tersedia
