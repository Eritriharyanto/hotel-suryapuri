from apps.payments.services import payments as payment_service
from apps.payments.services.webhook import handle_notification
from apps.reservations.tests.base import ResvTestCase, book, day, verified_user  # noqa: F401

from .fake import FakeGateway


class PayTestCase(ResvTestCase):
    """Inventaris + user dari ResvTestCase (Standard x2, Deluxe x1) dan gateway palsu yang bersih."""

    def setUp(self):
        super().setUp()
        FakeGateway.reset()
        self.addCleanup(FakeGateway.reset)

    def reservation(self, user=None, room_type=None, start=30, nights=2, **kw):
        return book(user or self.user, room_type or self.std, day(start), day(start + nights), **kw)

    def make_payment(self, reservation, user=None):
        payment, _ = payment_service.create_payment(user=user or self.user, reservation_id=reservation.pk)
        return payment

    def gateway_says(self, payment, raw_status, method="gopay", **kw):
        FakeGateway.set_status(payment.payment_code, raw_status, payment.amount, payment_type=method, **kw)

    def notify(self, payment, raw_status, method="gopay", **kw):
        """Gateway berubah status lalu mengirim notifikasi bertanda tangan valid. Mengembalikan (http, result)."""
        self.gateway_says(payment, raw_status, method, **{k: v for k, v in kw.items() if k in ("fraud_status", "transaction_id")})
        return handle_notification(FakeGateway.notification(payment.payment_code, raw_status, payment.amount, payment_type=method, **kw))

    def pay(self, reservation, method="gopay"):
        payment = self.make_payment(reservation)
        self.assertEqual(self.notify(payment, "settlement", method), (200, "applied"))
        payment.refresh_from_db()
        reservation.refresh_from_db()
        return payment
