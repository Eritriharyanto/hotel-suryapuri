"""Race condition pembayaran dengan koneksi database nyata (thread paralel)."""
from collections import Counter
from datetime import timedelta

from django.test import TransactionTestCase
from django.utils import timezone

from apps.payments.errors import PaymentInProgress
from apps.payments.models import Payment, PaymentStatus as PS, Refund
from apps.payments.services import payments as payment_service
from apps.payments.services.webhook import handle_notification
from apps.reservations.models import HotelSettings, Reservation, ReservationRoom, ReservationStatus as RS
from apps.reservations.services.cancellation import cancel_reservation
from apps.reservations.services.transitions import expire_if_stale
from apps.reservations.tests.base import book, day, make_inventory, verified_user
from apps.reservations.tests.test_concurrency import run_parallel

from .fake import FakeGateway


class PaymentConcurrencyTests(TransactionTestCase):
    def setUp(self):
        HotelSettings.get()
        FakeGateway.reset()
        self.addCleanup(FakeGateway.reset)
        self.user = verified_user()
        self.std, self.dlx, _ = make_inventory(standard=1, deluxe=1)
        self.r = book(self.user, self.std, day(30), day(32))

    def payment(self):
        return payment_service.create_payment(user=self.user, reservation_id=self.r.pk)[0]

    def settle(self, payment):
        FakeGateway.set_status(payment.payment_code, "settlement", payment.amount)
        return lambda _i=0: handle_notification(FakeGateway.notification(payment.payment_code, "settlement", payment.amount))

    def assertNoErrors(self, results):
        errors = [r for r in results if r[0] == "err"]
        self.assertFalse(errors, errors)

    def test_parallel_duplicate_webhooks_apply_once(self):
        p = self.payment()
        fn = self.settle(p)
        res = run_parallel(6, fn)
        self.assertNoErrors(res)
        self.assertEqual(Counter(r[1][1] for r in res), Counter({"applied": 1, "ignored_duplicate": 5}))
        self.assertEqual(Payment.objects.get(pk=p.pk).status, PS.PAID)
        self.assertEqual(Reservation.objects.get(pk=self.r.pk).status, RS.CONFIRMED)
        self.assertFalse(Refund.objects.exists())

    def test_webhook_races_with_hold_expiry(self):
        p = self.payment()
        Reservation.objects.filter(pk=self.r.pk).update(hold_expires_at=timezone.now() - timedelta(seconds=5))
        fn = self.settle(p)
        res = run_parallel(2, lambda i: fn() if i == 0 else expire_if_stale(self.r.pk))
        self.assertNoErrors(res)
        self.assertEqual(Payment.objects.get(pk=p.pk).status, PS.PAID)
        self.assertEqual(Reservation.objects.get(pk=self.r.pk).status, RS.CONFIRMED)  # kamar masih kosong -> dikonfirmasi
        self.assertFalse(Refund.objects.exists())
        self.assertEqual(ReservationRoom.objects.filter(reservation=self.r, is_active=True).count(), 1)

    def test_webhook_races_with_cancel_never_leaves_money_or_room_stuck(self):
        p = self.payment()
        fn = self.settle(p)
        res = run_parallel(2, lambda i: fn() if i == 0 else cancel_reservation(self.r.pk, actor=self.user))
        self.assertNoErrors(res)
        r = Reservation.objects.get(pk=self.r.pk)
        p = Payment.objects.get(pk=p.pk)
        self.assertEqual(r.status, RS.CANCELLED)
        self.assertEqual(p.status, PS.REFUNDED)  # uang kembali penuh apa pun urutannya (kebijakan >=7 hari: 100%)
        self.assertEqual(p.refunded_amount, p.amount)
        self.assertEqual(Refund.objects.count(), 1)
        self.assertEqual(ReservationRoom.objects.filter(reservation=r, is_active=True).count(), 0)

    def test_parallel_create_payment_makes_one_transaction(self):
        res = run_parallel(5, lambda i: payment_service.create_payment(user=self.user, reservation_id=self.r.pk))
        bad = [r for r in res if r[0] == "err" and not isinstance(r[1], PaymentInProgress)]
        self.assertFalse(bad, bad)
        self.assertEqual(Payment.objects.filter(reservation=self.r).count(), 1)
        self.assertEqual(len([c for c in FakeGateway.calls if c[0] == "create"]), 1)
        self.assertEqual(len({r[1][0].pk for r in res if r[0] == "ok"}), 1)
