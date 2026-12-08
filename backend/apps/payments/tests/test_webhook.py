from django.utils import timezone

from apps.notifications.models import Notification
from apps.payments.gateways.base import GatewayTransient
from apps.payments.models import Payment, PaymentEvent, PaymentStatus as PS, Refund, RefundReason
from apps.payments.services.webhook import handle_notification
from apps.reservations.models import Reservation, ReservationStatus as RS
from apps.reservations.services.cancellation import cancel_reservation
from apps.reservations.services.transitions import transition

from .base import PayTestCase, day
from .fake import FakeGateway


class WebhookTests(PayTestCase):
    def setUp(self):
        super().setUp()
        self.r = self.reservation()
        self.p = self.make_payment(self.r)

    def refresh(self):
        self.p.refresh_from_db()
        self.r.refresh_from_db()

    def test_settlement_confirms_reservation(self):
        self.assertEqual(self.notify(self.p, "settlement"), (200, "applied"))
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PAID, RS.CONFIRMED))
        self.assertIsNotNone(self.p.paid_at)
        self.assertEqual(self.p.payment_method, "gopay")
        self.assertTrue(Notification.objects.filter(user=self.user).exists())

    def test_invalid_signature_has_no_effect(self):
        FakeGateway.set_status(self.p.payment_code, "settlement", self.p.amount)
        payload = FakeGateway.notification(self.p.payment_code, "settlement", self.p.amount, signature="x" * 128)
        self.assertEqual(handle_notification(payload), (403, "invalid_signature"))
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PENDING, RS.WAITING_PAYMENT))
        self.assertFalse(PaymentEvent.objects.exists())

    def test_forged_notification_cannot_pay_when_gateway_says_pending(self):
        """Signature valid (mis. kunci bocor / replay) tapi Status API bilang pending -> tidak lunas."""
        FakeGateway.set_status(self.p.payment_code, "pending", self.p.amount)
        payload = FakeGateway.notification(self.p.payment_code, "settlement", self.p.amount)
        self.assertEqual(handle_notification(payload)[0], 200)  # hanya mencatat identitas transaksi
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PENDING, RS.WAITING_PAYMENT))

    def test_duplicate_notification_is_ignored(self):
        self.assertEqual(self.notify(self.p, "settlement"), (200, "applied"))
        self.assertEqual(self.notify(self.p, "settlement"), (200, "ignored_duplicate"))
        self.assertEqual(PaymentEvent.objects.count(), 1)
        self.assertFalse(Refund.objects.exists())

    def test_amount_mismatch_in_notification_changes_nothing_and_alerts_admin(self):
        from apps.accounts.models import Role
        from apps.accounts.tests.base import make_user
        make_user("adm@example.com", role=Role.ADMIN)
        FakeGateway.set_status(self.p.payment_code, "settlement", self.p.amount)
        payload = FakeGateway.notification(self.p.payment_code, "settlement", self.p.amount - 1)
        self.assertEqual(handle_notification(payload), (200, "amount_mismatch"))
        self.refresh()
        self.assertEqual(self.p.status, PS.PENDING)
        self.assertTrue(Notification.objects.filter(user__email="adm@example.com").exists())

    def test_amount_mismatch_from_status_api_changes_nothing(self):
        FakeGateway.set_status(self.p.payment_code, "settlement", self.p.amount + 1000)
        payload = FakeGateway.notification(self.p.payment_code, "settlement", self.p.amount)
        self.assertEqual(handle_notification(payload), (200, "amount_mismatch"))
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PENDING, RS.WAITING_PAYMENT))

    def test_unknown_order(self):
        payload = FakeGateway.notification("PAY-NOPE", "settlement", 1000)
        self.assertEqual(handle_notification(payload), (200, "unknown_order"))

    def test_bad_payloads(self):
        for bad in ([], "x", {}, {"order_id": ""}, {"order_id": 5}, {"order_id": "x" * 65}):
            self.assertEqual(handle_notification(bad), (400, "bad_payload"), bad)

    def test_gateway_down_returns_503_and_retry_is_processed(self):
        FakeGateway.set_status(self.p.payment_code, "settlement", self.p.amount)
        payload = FakeGateway.notification(self.p.payment_code, "settlement", self.p.amount)
        FakeGateway.status_error = GatewayTransient("down")
        self.assertEqual(handle_notification(payload), (503, "gateway_unavailable"))
        self.refresh()
        self.assertEqual(self.p.status, PS.PENDING)
        FakeGateway.status_error = None
        self.assertEqual(handle_notification(payload), (200, "applied"))
        self.refresh()
        self.assertEqual(self.p.status, PS.PAID)

    def test_pending_then_settlement_then_stale_pending_does_not_downgrade(self):
        self.notify(self.p, "pending")
        self.notify(self.p, "settlement")
        FakeGateway.set_status(self.p.payment_code, "settlement", self.p.amount)
        stale = FakeGateway.notification(self.p.payment_code, "pending", self.p.amount)  # notifikasi lama terlambat tiba
        handle_notification(stale)
        self.refresh()
        self.assertEqual(self.p.status, PS.PAID)

    def test_capture_challenge_is_not_paid_until_accepted(self):
        self.assertEqual(self.notify(self.p, "capture", "credit_card", fraud_status="challenge")[0], 200)
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PENDING, RS.WAITING_PAYMENT))
        self.assertEqual(self.notify(self.p, "capture", "credit_card", fraud_status="accept"), (200, "applied"))
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PAID, RS.CONFIRMED))

    def test_deny_fails_payment_and_allows_new_attempt(self):
        self.assertEqual(self.notify(self.p, "deny"), (200, "applied"))
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.FAILED, RS.WAITING_PAYMENT))
        again = self.make_payment(self.r)
        self.assertNotEqual(again.pk, self.p.pk)

    def test_expire_marks_payment_expired(self):
        self.assertEqual(self.notify(self.p, "expire"), (200, "applied"))
        self.refresh()
        self.assertEqual(self.p.status, PS.EXPIRED)

    # ------------------------------------------------------------------ pembayaran bermasalah
    def test_late_payment_with_room_still_free_confirms_reservation(self):
        transition(self.r.pk, RS.EXPIRED, reason="hold_expired")
        self.assertEqual(self.notify(self.p, "settlement"), (200, "applied"))
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PAID, RS.CONFIRMED))
        self.assertFalse(Refund.objects.exists())

    def test_late_payment_with_room_taken_is_refunded(self):
        transition(self.r.pk, RS.EXPIRED, reason="hold_expired")
        # kamar Standard (2 unit) diambil orang lain di tanggal yang sama
        from apps.reservations.tests.base import book, verified_user
        other = verified_user("o@example.com")
        book(other, self.std, day(30), day(32), qty=2, guests=2)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.notify(self.p, "settlement"), (200, "applied"))
        self.refresh()
        self.assertEqual(self.r.status, RS.EXPIRED)
        self.assertEqual(self.p.status, PS.REFUNDED)
        refund = Refund.objects.get()
        self.assertEqual((refund.reason, refund.amount, refund.status), (RefundReason.LATE_PAYMENT, self.p.amount, "completed"))

    def test_payment_after_cancel_is_refunded_in_full(self):
        cancel_reservation(self.r.pk, actor=self.user)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.notify(self.p, "settlement"), (200, "applied"))
        self.refresh()
        self.assertEqual(self.r.status, RS.CANCELLED)
        self.assertEqual(self.p.status, PS.REFUNDED)
        self.assertEqual(Refund.objects.get().reason, RefundReason.PAID_AFTER_CANCEL)

    def test_duplicate_payment_for_confirmed_reservation_is_refunded(self):
        self.notify(self.p, "settlement")
        # percobaan bayar kedua (mis. tab lain) yang juga lunas di gateway
        second = Payment.objects.create(
            reservation=self.r, payment_code="PAY-HTL-DUPLICAT-AAAAAA", amount=self.p.amount, gateway="fake",
            status=PS.PENDING, expired_at=timezone.now(),
        )
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.notify(second, "settlement"), (200, "applied"))
        second.refresh_from_db()
        self.refresh()
        self.assertEqual((self.p.status, self.r.status), (PS.PAID, RS.CONFIRMED))
        self.assertEqual(second.status, PS.REFUNDED)
        self.assertEqual(Refund.objects.get().reason, RefundReason.DUPLICATE_PAYMENT)

    def test_webhook_endpoint_needs_no_csrf_or_login(self):
        from rest_framework.test import APIClient
        client = APIClient(enforce_csrf_checks=True)
        FakeGateway.set_status(self.p.payment_code, "settlement", self.p.amount)
        payload = FakeGateway.notification(self.p.payment_code, "settlement", self.p.amount)
        resp = client.post("/api/payments/webhook/", payload, format="json")
        self.assertEqual((resp.status_code, resp.json()), (200, {"status": "applied"}))
        bad = client.post("/api/payments/webhook/", {**payload, "signature_key": "no"}, format="json")
        self.assertEqual(bad.status_code, 403)
