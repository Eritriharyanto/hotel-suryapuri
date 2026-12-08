"""Race condition operasional dengan koneksi database nyata (thread paralel)."""
from collections import Counter

from django.test import TransactionTestCase

from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.operations.errors import OperationError
from apps.operations.models import CheckIn, CheckOut
from apps.operations.services import stays
from apps.payments.models import Payment, PaymentStatus as PS
from apps.payments.services import payments as payment_service
from apps.payments.services.webhook import handle_notification
from apps.payments.tests.fake import FakeGateway
from apps.reservations.models import HotelSettings, Reservation, ReservationStatus as RS
from apps.reservations.services.cancellation import cancel_reservation
from apps.reservations.tests.base import book, day, make_inventory, verified_user
from apps.reservations.tests.test_concurrency import run_parallel
from apps.rooms.models import Room

ID = dict(identity_type="ktp", identity_number="3271012345678901")


class OpsConcurrencyTests(TransactionTestCase):
    def setUp(self):
        HotelSettings.get()
        FakeGateway.reset()
        self.addCleanup(FakeGateway.reset)
        self.user = verified_user()
        self.recep = make_user("recep@example.com", role=Role.RECEPTIONIST)
        self.recep2 = make_user("recep2@example.com", role=Role.RECEPTIONIST)
        self.std, self.dlx, _ = make_inventory(standard=1, deluxe=1)
        self.r = book(self.user, self.std, day(0), day(2))
        p = payment_service.create_payment(user=self.user, reservation_id=self.r.pk)[0]
        FakeGateway.set_status(p.payment_code, "settlement", p.amount)
        handle_notification(FakeGateway.notification(p.payment_code, "settlement", p.amount))

    def errors(self, res, allowed=(OperationError,)):
        bad = [r for r in res if r[0] == "err" and not isinstance(r[1], allowed)]
        self.assertFalse(bad, bad)

    def test_two_receptionists_check_in_same_guest_only_one_wins(self):
        res = run_parallel(2, lambda i: stays.check_in(self.r.pk, actor=(self.recep, self.recep2)[i], **ID))
        self.errors(res)
        self.assertEqual(Counter(r[0] for r in res), Counter({"ok": 1, "err": 1}))
        self.assertEqual(CheckIn.objects.count(), 1)
        self.assertEqual(Reservation.objects.get(pk=self.r.pk).status, RS.CHECKED_IN)

    def test_double_check_out_only_one_wins(self):
        stays.check_in(self.r.pk, actor=self.recep, **ID)
        res = run_parallel(4, lambda i: stays.check_out(self.r.pk, actor=self.recep))
        self.errors(res)
        self.assertEqual(sum(r[0] == "ok" for r in res), 1)
        self.assertEqual(CheckOut.objects.count(), 1)
        self.assertEqual(Room.objects.get(reservation_rooms__reservation=self.r).status, "cleaning")

    def test_check_in_races_with_customer_cancel_without_deadlock_or_split_state(self):
        from rest_framework.exceptions import APIException
        res = run_parallel(2, lambda i: stays.check_in(self.r.pk, actor=self.recep, **ID) if i == 0
                           else cancel_reservation(self.r.pk, actor=self.user))
        self.errors(res, allowed=(OperationError, APIException))
        r = Reservation.objects.get(pk=self.r.pk)
        self.assertIn(r.status, (RS.CHECKED_IN, RS.CANCELLED))
        self.assertEqual(CheckIn.objects.count(), 1 if r.status == RS.CHECKED_IN else 0)
        room = Room.objects.get(room_type=self.std)
        self.assertEqual(room.status, "occupied" if r.status == RS.CHECKED_IN else "available")
