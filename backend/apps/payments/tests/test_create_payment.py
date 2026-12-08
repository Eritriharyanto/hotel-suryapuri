from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.payments.errors import GatewayUnavailable, PaymentInProgress, PaymentNotAllowed
from apps.payments.gateways.base import GatewayAuthError, GatewayRejected, GatewayTransient
from apps.payments.models import Payment, PaymentStatus
from apps.payments.services import payments as svc
from apps.reservations.models import Reservation
from apps.reservations.services.transitions import transition

from .base import PayTestCase, verified_user
from .fake import FakeGateway


class CreatePaymentTests(PayTestCase):
    def test_creates_pending_payment_with_amount_from_database(self):
        r = self.reservation()
        payment, created = svc.create_payment(user=self.user, reservation_id=r.pk)
        self.assertTrue(created)
        self.assertEqual((payment.status, payment.amount, payment.gateway), (PaymentStatus.PENDING, r.total_price, "fake"))
        self.assertEqual(payment.snap_token, f"tok-{payment.payment_code}")
        self.assertEqual(payment.expired_at, r.hold_expires_at)
        self.assertRegex(payment.payment_code, r"^PAY-HTL-[A-Z0-9]{8}-[A-F0-9]{6}$")
        self.assertEqual(FakeGateway.calls, [("create", payment.payment_code, str(r.total_price))])

    def test_second_call_reuses_pending_payment(self):
        r = self.reservation()
        first, _ = svc.create_payment(user=self.user, reservation_id=r.pk)
        second, created = svc.create_payment(user=self.user, reservation_id=r.pk)
        self.assertEqual((second.pk, created), (first.pk, False))
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(len([c for c in FakeGateway.calls if c[0] == "create"]), 1)

    def test_other_users_reservation_is_404(self):
        r = self.reservation()
        with self.assertRaises(NotFound):
            svc.create_payment(user=verified_user("other@example.com"), reservation_id=r.pk)
        self.assertFalse(Payment.objects.exists())

    def test_only_waiting_payment_can_be_paid(self):
        for target in ("confirmed", "cancelled", "expired"):
            with self.subTest(status=target):
                r = self.reservation(start=40 + len(target))
                transition(r.pk, target)
                with self.assertRaises(PaymentNotAllowed):
                    svc.create_payment(user=self.user, reservation_id=r.pk)
        self.assertFalse(Payment.objects.exists())

    def test_hold_almost_over_is_rejected(self):
        r = self.reservation()
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at=timezone.now() + timedelta(seconds=60))
        with self.assertRaises(PaymentNotAllowed):
            svc.create_payment(user=self.user, reservation_id=r.pk)

    def test_gateway_failure_marks_payment_failed_and_allows_retry(self):
        r = self.reservation()
        for err in (GatewayTransient("x"), GatewayAuthError("x"), GatewayRejected("400", "x")):
            FakeGateway.create_error = err
            with self.subTest(err=type(err).__name__), self.assertRaises(GatewayUnavailable):
                svc.create_payment(user=self.user, reservation_id=r.pk)
            self.assertFalse(Payment.objects.filter(status=PaymentStatus.PENDING).exists())
        FakeGateway.create_error = None
        payment, created = svc.create_payment(user=self.user, reservation_id=r.pk)
        self.assertTrue(created)
        self.assertEqual(Payment.objects.filter(reservation=r).count(), 4)  # 3 gagal + 1 baru; kode order tidak pernah dipakai ulang
        self.assertEqual(len({p.payment_code for p in Payment.objects.all()}), 4)

    def test_payment_being_created_by_another_request_is_in_progress(self):
        r = self.reservation()
        Payment.objects.create(reservation=r, payment_code="PAY-X-1", amount=r.total_price, gateway="fake", expired_at=r.hold_expires_at)
        with self.assertRaises(PaymentInProgress):
            svc.create_payment(user=self.user, reservation_id=r.pk)

    def test_stale_tokenless_attempt_is_superseded(self):
        r = self.reservation()
        old = Payment.objects.create(reservation=r, payment_code="PAY-X-1", amount=r.total_price, gateway="fake", expired_at=r.hold_expires_at)
        Payment.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(minutes=5))
        payment, created = svc.create_payment(user=self.user, reservation_id=r.pk)
        old.refresh_from_db()
        self.assertTrue(created)
        self.assertEqual((old.status, old.status_detail), (PaymentStatus.FAILED, "superseded"))

    def test_reservation_cancelled_while_waiting_for_gateway(self):
        r = self.reservation()
        real = FakeGateway.create_transaction

        def create_then_cancel(self_, **kw):
            out = real(self_, **kw)
            transition(r.pk, "cancelled")  # pelanggan membatalkan saat menunggu respons gateway
            return out

        with mock.patch.object(FakeGateway, "create_transaction", create_then_cancel):
            with self.assertRaises(PaymentNotAllowed):
                svc.create_payment(user=self.user, reservation_id=r.pk)
        p = Payment.objects.get()
        self.assertEqual((p.status, p.status_detail), (PaymentStatus.FAILED, "reservation_changed"))  # tidak ikut rollback
        self.assertEqual(p.snap_token, "")


class PaymentApiTests(PayTestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def test_create_endpoint_returns_snap_token_for_owner(self):
        r = self.reservation()
        resp = self.client.post("/api/payments/create/", {"reservation_id": str(r.pk), "amount": 1, "status": "paid"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        d = resp.json()
        self.assertEqual((d["status"], d["amount"], d["can_pay"]), ("pending", f"{r.total_price:.2f}", True))
        self.assertEqual(d["snap_token"], f"tok-{d['payment_code']}")
        again = self.client.post("/api/payments/create/", {"reservation_id": str(r.pk)}, format="json")
        self.assertEqual((again.status_code, again.json()["id"]), (200, d["id"]))

    def test_create_validation_and_ownership(self):
        self.assertEqual(self.client.post("/api/payments/create/", {}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/payments/create/", {"reservation_id": "bukan-uuid"}, format="json").status_code, 400)
        other = self.reservation(user=verified_user("o@example.com"), start=50)
        self.assertEqual(self.client.post("/api/payments/create/", {"reservation_id": str(other.pk)}, format="json").status_code, 404)

    def test_gateway_down_gives_502_in_standard_format(self):
        r = self.reservation()
        FakeGateway.create_error = GatewayTransient("x")
        resp = self.client.post("/api/payments/create/", {"reservation_id": str(r.pk)}, format="json")
        self.assertEqual((resp.status_code, resp.json()["code"]), (502, "gateway_unavailable"))

    def test_token_hidden_once_not_payable(self):
        p = self.make_payment(self.reservation())
        self.notify(p, "settlement")
        d = self.client.get(f"/api/payments/{p.pk}/").json()
        self.assertEqual((d["status"], d["can_pay"], d["snap_token"], d["redirect_url"]), ("paid", False, None, None))

    def test_detail_is_owner_only(self):
        p = self.make_payment(self.reservation())
        self.assertEqual(self.client.get(f"/api/payments/{p.pk}/").status_code, 200)
        other = self.client_class()
        verified_user("o@example.com")
        other.post("/api/auth/login/", {"email": "o@example.com", "password": "Tr0ub4dor-horse-battery"}, format="json")
        self.assertEqual(other.get(f"/api/payments/{p.pk}/").status_code, 404)
        self.assertEqual(other.post(f"/api/payments/{p.pk}/sync/").status_code, 404)
        anon = self.client_class()
        self.assertEqual(anon.get(f"/api/payments/{p.pk}/").status_code, 401)

    def test_receptionist_cannot_use_customer_payment_api(self):
        from apps.accounts.models import Role, User
        User.objects.create_user(email="r@example.com", password="Tr0ub4dor-horse-battery", name="R", role=Role.RECEPTIONIST)
        c = self.client_class()
        c.post("/api/auth/login/", {"email": "r@example.com", "password": "Tr0ub4dor-horse-battery"}, format="json")
        p = self.make_payment(self.reservation())
        self.assertEqual(c.get(f"/api/payments/{p.pk}/").status_code, 403)
        self.assertEqual(c.post("/api/payments/create/", {"reservation_id": str(p.reservation_id)}, format="json").status_code, 403)

    def test_sync_pulls_status_from_gateway_without_trusting_client(self):
        p = self.make_payment(self.reservation())
        r = self.client.post(f"/api/payments/{p.pk}/sync/")
        self.assertEqual((r.status_code, r.json()["sync_result"], r.json()["status"]), (200, "not_started", "pending"))
        # klien tidak bisa memaksa status; hanya status dari gateway yang berlaku
        self.gateway_says(p, "settlement")
        r = self.client.post(f"/api/payments/{p.pk}/sync/", {"status": "paid", "transaction_status": "pending"}, format="json")
        self.assertEqual((r.json()["sync_result"], r.json()["status"]), ("applied", "paid"))
        p.reservation.refresh_from_db()
        self.assertEqual(p.reservation.status, "confirmed")
        self.assertEqual(self.client.post(f"/api/payments/{p.pk}/sync/").json()["sync_result"], "ignored_duplicate")

    def test_sync_when_gateway_down_is_502(self):
        p = self.make_payment(self.reservation())
        FakeGateway.status_error = GatewayTransient("x")
        self.assertEqual(self.client.post(f"/api/payments/{p.pk}/sync/").status_code, 502)

    def test_reservation_detail_includes_payment_summary(self):
        r = self.reservation()
        self.assertIsNone(self.client.get(f"/api/reservations/{r.pk}/").json()["payment"])
        p = self.make_payment(r)
        d = self.client.get(f"/api/reservations/{r.pk}/").json()
        self.assertEqual((d["payment"]["id"], d["payment"]["status"], d["payment"]["can_pay"]), (str(p.pk), "pending", True))
        self.assertNotIn("snap_token", d["payment"])
        self.assertEqual(d["refunds"], [])
