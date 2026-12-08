from decimal import Decimal

from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.notifications.models import Notification
from apps.payments import tasks
from apps.payments.errors import RefundNotAllowed
from apps.payments.gateways.base import GatewayAuthError, GatewayRejected, GatewayTransient
from apps.payments.models import PaymentStatus as PS, Refund, RefundReason, RefundStatus as RS
from apps.payments.services import refunds
from apps.reservations.errors import CancellationNotAllowed
from apps.reservations.models import ReservationStatus
from apps.reservations.services.cancellation import cancel_reservation

from .base import PayTestCase
from .fake import FakeGateway


class RefundPolicyTests(PayTestCase):
    def cancel_paid(self, start, method="gopay"):
        r = self.reservation(start=start)
        payment = self.pay(r, method)
        with self.captureOnCommitCallbacks(execute=True):
            cancel_reservation(r.pk, actor=self.user)
        payment.refresh_from_db()
        r.refresh_from_db()
        return r, payment

    def test_full_refund_when_far_ahead(self):
        r, p = self.cancel_paid(30)
        refund = Refund.objects.get()
        self.assertEqual((refund.amount, refund.status, refund.reason), (r.total_price, RS.COMPLETED, RefundReason.CANCELLATION))
        self.assertEqual((p.status, p.refunded_amount, r.status), (PS.REFUNDED, r.total_price, ReservationStatus.CANCELLED))
        self.assertEqual(len([c for c in FakeGateway.calls if c[0] == "refund"]), 1)

    def test_half_refund_in_middle_tier_keeps_payment_paid(self):
        r, p = self.cancel_paid(5)
        refund = Refund.objects.get()
        self.assertEqual(refund.amount, r.total_price / 2)
        self.assertEqual((refund.status, p.status, p.refunded_amount), (RS.COMPLETED, PS.PAID, refund.amount))

    def test_no_refund_inside_last_tier(self):
        r, p = self.cancel_paid(2)
        self.assertFalse(Refund.objects.exists())
        self.assertEqual((p.status, r.status), (PS.PAID, ReservationStatus.CANCELLED))

    def test_cancel_unpaid_creates_no_refund_and_expires_gateway_transaction(self):
        r = self.reservation()
        p = self.make_payment(r)
        with self.captureOnCommitCallbacks(execute=True):
            cancel_reservation(r.pk, actor=self.user)
        self.assertFalse(Refund.objects.exists())
        self.assertIn(("expire", p.payment_code), FakeGateway.calls)

    def test_cancel_not_allowed_keeps_everything(self):
        r = self.reservation()
        cancel_reservation(r.pk, actor=self.user)
        with self.assertRaises(CancellationNotAllowed):
            cancel_reservation(r.pk, actor=self.user)

    def test_unsupported_method_goes_to_manual(self):
        make_user("adm@example.com", role=Role.ADMIN)
        r, p = self.cancel_paid(30, method="bank_transfer")
        refund = Refund.objects.get()
        self.assertEqual(refund.status, RS.MANUAL_REQUIRED)
        self.assertEqual(p.status, PS.PAID)
        self.assertFalse([c for c in FakeGateway.calls if c[0] == "refund"])
        self.assertTrue(Notification.objects.filter(user__email="adm@example.com").exists())

    def test_gateway_rejection_goes_to_manual(self):
        FakeGateway.refund_error = GatewayRejected("nope")
        r, p = self.cancel_paid(30)
        self.assertEqual(Refund.objects.get().status, RS.MANUAL_REQUIRED)
        self.assertEqual(p.status, PS.PAID)

    def test_transient_error_is_retried_with_same_key_and_never_doubles(self):
        r = self.reservation()
        p = self.pay(r)
        with self.captureOnCommitCallbacks(execute=False):
            refund = refunds.create_refund(p, p.amount, RefundReason.ADMIN)
        FakeGateway.refund_error = GatewayTransient("timeout")
        with self.assertRaises(GatewayTransient):
            refunds.process_refund(refund.pk)
        FakeGateway.refund_error = None
        self.assertEqual(refunds.process_refund(refund.pk), RS.COMPLETED)
        refund.refresh_from_db()
        p.refresh_from_db()
        keys = {c[3] for c in FakeGateway.calls if c[0] == "refund"}
        self.assertEqual(len(keys), 1)
        self.assertEqual((p.refunded_amount, p.status), (p.amount, PS.REFUNDED))
        self.assertEqual(refunds.process_refund(refund.pk), RS.COMPLETED)  # idempoten

    def test_duplicate_key_reply_is_verified_against_gateway_status(self):
        r = self.reservation()
        p = self.pay(r)
        refund = refunds.create_refund(p, p.amount, RefundReason.ADMIN)
        self.assertEqual(refunds.process_refund(refund.pk), RS.COMPLETED)
        # simulasikan: refund terkirim ke gateway tetapi respons hilang -> status lokal kembali processing
        Refund.objects.filter(pk=refund.pk).update(status=RS.PROCESSING)
        p.refresh_from_db()
        type(p).objects.filter(pk=p.pk).update(status=PS.PAID, refunded_amount=0)
        self.assertEqual(refunds.process_refund(refund.pk), RS.COMPLETED)

    def test_duplicate_key_without_refund_status_becomes_manual(self):
        r = self.reservation()
        p = self.pay(r)
        refund = Refund.objects.create(reservation=r, payment=p, amount=p.amount, reason=RefundReason.ADMIN, refund_key="RF-dup")
        FakeGateway._orders[p.payment_code]["refund_keys"] = ["RF-dup"]
        FakeGateway.set_status(p.payment_code, "settlement", p.amount)
        self.assertEqual(refunds.process_refund(refund.pk), RS.MANUAL_REQUIRED)

    def test_automatic_refund_is_unique_per_payment(self):
        r = self.reservation()
        p = self.pay(r)
        a = refunds.create_refund(p, p.amount, RefundReason.LATE_PAYMENT)
        b = refunds.create_refund(p, p.amount, RefundReason.LATE_PAYMENT)
        self.assertEqual(a.pk, b.pk)

    def test_cannot_refund_more_than_paid_or_unpaid(self):
        r = self.reservation()
        pending = self.make_payment(r)
        with self.assertRaises(RefundNotAllowed):
            refunds.create_refund(pending, Decimal("1000"), RefundReason.ADMIN)
        r2 = self.reservation(start=50)
        p = self.pay(r2)
        with self.captureOnCommitCallbacks(execute=False):
            refunds.create_refund(p, p.amount - 1000, RefundReason.ADMIN)
            with self.assertRaises(RefundNotAllowed):
                refunds.create_refund(p, Decimal("1001"), RefundReason.ADMIN)
            with self.assertRaises(RefundNotAllowed):
                refunds.create_refund(p, Decimal("0"), RefundReason.ADMIN)

    def test_task_exhausted_retries_fall_back_to_manual(self):
        r = self.reservation()
        p = self.pay(r)
        with self.captureOnCommitCallbacks(execute=False):
            refund = refunds.create_refund(p, p.amount, RefundReason.ADMIN)
        FakeGateway.refund_error = GatewayAuthError("bad key")
        task = tasks.process_refund_task
        task.push_request(retries=task.max_retries)
        try:
            self.assertEqual(task.run(refund.pk), RS.MANUAL_REQUIRED)
        finally:
            task.pop_request()
        refund.refresh_from_db()
        self.assertEqual(refund.status, RS.MANUAL_REQUIRED)


class AdminRefundApiTests(PayTestCase):
    def setUp(self):
        super().setUp()
        make_user("adm@example.com", role=Role.ADMIN)
        self.r = self.reservation()
        self.p = self.pay(self.r, "bank_transfer")

    def admin(self):
        self.client.cookies.clear()
        self.login("adm@example.com")

    def test_only_admin_can_use(self):
        for url in ("/api/admin/payments/", "/api/admin/refunds/"):
            self.assertEqual(self.client.get(url).status_code, 401)
        self.login()
        for url in ("/api/admin/payments/", "/api/admin/refunds/"):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_manual_refund_flow_complete(self):
        self.admin()
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post("/api/admin/refunds/", {"payment": str(self.p.pk), "amount": "100000", "note": "kompensasi"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        rid = resp.json()["id"]
        self.assertEqual(Refund.objects.get(pk=rid).status, RS.MANUAL_REQUIRED)  # bank_transfer tidak bisa lewat API
        bad = self.client.post(f"/api/admin/refunds/{rid}/complete-manual/", {}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post(f"/api/admin/refunds/{rid}/complete-manual/", {"reference": "TRF-123"}, format="json")
        self.assertEqual((ok.status_code, ok.json()["status"]), (200, "completed"))
        self.p.refresh_from_db()
        self.assertEqual(self.p.refunded_amount, Decimal("100000"))
        again = self.client.post(f"/api/admin/refunds/{rid}/complete-manual/", {"reference": "TRF-123"}, format="json")
        self.assertEqual(again.status_code, 409)

    def test_refund_over_amount_and_unknown_payment_rejected(self):
        self.admin()
        over = self.client.post("/api/admin/refunds/", {"payment": str(self.p.pk), "amount": str(self.p.amount + 1)}, format="json")
        self.assertEqual(over.status_code, 409, over.content)
        missing = self.client.post("/api/admin/refunds/", {"payment": "00000000-0000-0000-0000-000000000000", "amount": "10"}, format="json")
        self.assertEqual(missing.status_code, 404)

    def test_retry_manual_refund(self):
        self.admin()
        refund = Refund.objects.create(reservation=self.r, payment=self.p, amount=Decimal("1000"), reason=RefundReason.ADMIN,
                                       refund_key="RF-x", status=RS.MANUAL_REQUIRED)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(f"/api/admin/refunds/{refund.pk}/retry/")
        self.assertEqual(resp.status_code, 200)
        refund.refresh_from_db()
        self.assertEqual(refund.status, RS.MANUAL_REQUIRED)  # bank_transfer: tetap manual
        ok = Refund.objects.create(reservation=self.r, payment=self.p, amount=Decimal("1000"), reason=RefundReason.ADMIN,
                                   refund_key="RF-y", status=RS.COMPLETED)
        self.assertEqual(self.client.post(f"/api/admin/refunds/{ok.pk}/retry/").status_code, 409)

    def test_payments_list_filter_and_sync(self):
        self.admin()
        resp = self.client.get(f"/api/admin/payments/?status=paid")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        rows = data["results"] if isinstance(data, dict) else data
        self.assertEqual(len(rows), 1)
        sync = self.client.post(f"/api/admin/payments/{self.p.pk}/sync/")
        self.assertEqual(sync.status_code, 200, sync.content)
        self.assertEqual(self.client.post("/api/admin/payments/", {}, format="json").status_code, 405)
