from itertools import product

from apps.reservations.errors import InvalidTransition, RoomsUnavailable
from apps.reservations.models import Reservation, ReservationRoom, ReservationStatus as S
from apps.reservations.services.transitions import expire_if_stale, transition
from apps.reservations.state import TRANSITIONS

from .base import ResvTestCase, book, day


class StateMachineTests(ResvTestCase):
    def make(self, status):
        r = book(self.user, self.dlx, day(10), day(12))
        Reservation.objects.filter(pk=r.pk).update(status=status)
        ReservationRoom.objects.filter(reservation=r).update(is_active=status in (S.WAITING_PAYMENT, S.CONFIRMED, S.CHECKED_IN))
        return r

    def test_every_pair_matches_table(self):
        for src, dst in product(S.values, S.values):
            with self.subTest(src=src, dst=dst):
                r = self.make(src)
                if dst in TRANSITIONS[src]:
                    if src == S.EXPIRED:
                        continue  # dibahas khusus di bawah
                    self.assertEqual(transition(r.pk, dst).status, dst)
                else:
                    with self.assertRaises(InvalidTransition):
                        transition(r.pk, dst)
                    r.refresh_from_db()
                    self.assertEqual(r.status, src)
                r.delete()

    def test_checked_out_to_waiting_payment_rejected(self):
        r = self.make(S.CHECKED_OUT)
        with self.assertRaises(InvalidTransition):
            transition(r.pk, S.WAITING_PAYMENT)

    def test_history_is_recorded(self):
        r = book(self.user, self.dlx, day(10), day(12))
        transition(r.pk, S.CONFIRMED, reason="paid")
        self.assertEqual(list(r.history.values_list("from_status", "to_status")),
                         [("", "waiting_payment"), ("waiting_payment", "confirmed")])

    def test_cancel_frees_room_and_clears_hold(self):
        r = book(self.user, self.dlx, day(10), day(12))
        transition(r.pk, S.CANCELLED, actor=self.user, reason="x")
        r.refresh_from_db()
        self.assertIsNone(r.hold_expires_at)
        self.assertFalse(ReservationRoom.objects.get(reservation=r).is_active)
        book(self.user, self.dlx, day(10), day(12))  # kamar bisa dipesan lagi

    def test_late_payment_reactivates_when_room_still_free(self):
        r = book(self.user, self.dlx, day(10), day(12))
        transition(r.pk, S.EXPIRED, reason="hold_expired")
        self.assertEqual(transition(r.pk, S.CONFIRMED, reason="late_payment").status, S.CONFIRMED)
        self.assertTrue(ReservationRoom.objects.get(reservation=r).is_active)

    def test_late_payment_fails_when_room_taken(self):
        r = book(self.user, self.dlx, day(10), day(12))
        transition(r.pk, S.EXPIRED, reason="hold_expired")
        book(self.user, self.dlx, day(11), day(13))  # orang lain mengambil kamar
        with self.assertRaises(RoomsUnavailable):
            transition(r.pk, S.CONFIRMED, reason="late_payment")
        r.refresh_from_db()
        self.assertEqual(r.status, S.EXPIRED)  # transaksi di-rollback utuh
        self.assertFalse(ReservationRoom.objects.get(reservation=r).is_active)

    def test_expire_if_stale_is_conditional(self):
        r = book(self.user, self.dlx, day(10), day(12))
        self.assertFalse(expire_if_stale(r.pk))  # hold belum lewat
        transition(r.pk, S.CONFIRMED)
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at="2000-01-01T00:00:00Z")
        self.assertFalse(expire_if_stale(r.pk))  # sudah confirmed: tidak boleh di-expire
