from datetime import timedelta

from django.utils import timezone

from apps.payments import tasks
from apps.payments.gateways.base import GatewayTransient
from apps.payments.models import Payment, PaymentStatus as PS, Refund, RefundReason, RefundStatus as RS
from apps.reservations.models import Reservation, ReservationStatus as RStatus

from .base import PayTestCase
from .fake import FakeGateway


class TaskTests(PayTestCase):
    def age(self, payment, *, created=None, expires=None):
        updates = {}
        if created:
            updates["created_at"] = timezone.now() - created
        if expires is not None:
            updates["expired_at"] = timezone.now() - expires
        Payment.objects.filter(pk=payment.pk).update(**updates)

    def test_stuck_creation_is_failed(self):
        r = self.reservation()
        p = Payment.objects.create(reservation=r, payment_code="PAY-HTL-STUCK000-AAAAAA", amount=r.total_price, gateway="fake",
                                   status=PS.PENDING, expired_at=r.hold_expires_at)
        self.age(p, created=timedelta(minutes=5))
        self.assertEqual(tasks.expire_stale_payments()["stuck_creations"], 1)
        p.refresh_from_db()
        self.assertEqual((p.status, p.status_detail), (PS.FAILED, "creation_stuck"))

    def test_reconcile_catches_missed_webhook(self):
        r = self.reservation()
        p = self.make_payment(r)
        self.age(p, created=timedelta(minutes=15))
        self.gateway_says(p, "settlement")  # webhook tidak pernah datang
        tasks.reconcile_pending_payments()
        p.refresh_from_db()
        r.refresh_from_db()
        self.assertEqual((p.status, r.status), (PS.PAID, RStatus.CONFIRMED))

    def test_reconcile_skips_recent_payments(self):
        r = self.reservation()
        p = self.make_payment(r)
        self.gateway_says(p, "settlement")
        self.assertEqual(tasks.reconcile_pending_payments(), {"checked": 0})
        p.refresh_from_db()
        self.assertEqual(p.status, PS.PENDING)

    def test_expired_unused_payment_is_expired_and_hold_released(self):
        r = self.reservation()
        p = self.make_payment(r)
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at=timezone.now() - timedelta(minutes=10))
        self.age(p, expires=timedelta(minutes=10))
        FakeGateway._orders.pop(p.payment_code, None)  # pelanggan tidak pernah memilih metode bayar
        tasks.expire_stale_payments()
        p.refresh_from_db()
        r.refresh_from_db()
        self.assertEqual((p.status, r.status), (PS.EXPIRED, RStatus.EXPIRED))

    def test_expired_payment_that_was_actually_paid_is_settled_not_expired(self):
        r = self.reservation()
        p = self.make_payment(r)
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at=timezone.now() - timedelta(minutes=10))
        self.age(p, expires=timedelta(minutes=10))
        self.gateway_says(p, "settlement")
        tasks.expire_stale_payments()
        p.refresh_from_db()
        r.refresh_from_db()
        self.assertEqual((p.status, r.status), (PS.PAID, RStatus.CONFIRMED))

    def test_gateway_error_during_reconcile_is_skipped_not_fatal(self):
        r = self.reservation()
        p = self.make_payment(r)
        self.age(p, created=timedelta(minutes=15))
        FakeGateway.status_error = GatewayTransient("down")
        tasks.reconcile_pending_payments()
        p.refresh_from_db()
        self.assertEqual(p.status, PS.PENDING)

    def test_retry_stuck_refunds_resends_with_same_key(self):
        r = self.reservation()
        p = self.pay(r)
        refund = Refund.objects.create(reservation=r, payment=p, amount=p.amount, reason=RefundReason.ADMIN,
                                       refund_key="RF-stuck", status=RS.PROCESSING)
        self.assertEqual(tasks.retry_stuck_refunds(), 0)  # baru saja diperbarui
        Refund.objects.filter(pk=refund.pk).update(updated_at=timezone.now() - timedelta(minutes=30))
        self.assertEqual(tasks.retry_stuck_refunds(), 1)
        refund.refresh_from_db()
        self.assertEqual(refund.status, RS.COMPLETED)
        self.assertEqual([c[3] for c in FakeGateway.calls if c[0] == "refund"], ["RF-stuck"])

    def test_expire_gateway_task(self):
        r = self.reservation()
        p = self.make_payment(r)
        self.assertEqual(tasks.expire_gateway_transaction_task(p.pk), "expired")
        self.notify(p, "settlement")
        self.assertEqual(tasks.expire_gateway_transaction_task(p.pk), "skip")
