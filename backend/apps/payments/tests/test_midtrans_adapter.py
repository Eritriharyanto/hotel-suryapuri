import base64
import re
from datetime import datetime, timedelta, timezone as dt_tz
from decimal import Decimal
from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from apps.payments.gateways.base import (
    GatewayAuthError, GatewayNotFound, GatewayRejected, GatewayTransient, Outcome,
)
from apps.payments.gateways.midtrans import MidtransGateway, compute_signature, map_outcome

PATCH = "apps.payments.gateways.midtrans.requests.request"
NOW = datetime(2026, 11, 1, 3, 0, 0, tzinfo=dt_tz.utc)  # 10:00 WIB


def resp(status, body):
    m = mock.Mock()
    m.status_code = status
    m.json.return_value = body
    return m


def gw():
    return MidtransGateway()


class OutcomeMappingTests(SimpleTestCase):
    def test_mapping_table(self):
        cases = [
            (("capture", "accept"), Outcome.PAID), (("capture", ""), Outcome.PAID),
            (("capture", "challenge"), Outcome.CHALLENGE), (("capture", "deny"), Outcome.FAILED),
            (("settlement", ""), Outcome.PAID), (("pending", ""), Outcome.PENDING), (("authorize", ""), Outcome.PENDING),
            (("deny", ""), Outcome.FAILED), (("cancel", ""), Outcome.FAILED), (("failure", ""), Outcome.FAILED),
            (("expire", ""), Outcome.EXPIRED), (("refund", ""), Outcome.REFUNDED),
            (("partial_refund", ""), Outcome.PARTIAL_REFUND), (("chargeback", ""), Outcome.CHARGEBACK),
            (("sesuatu-yang-baru", ""), Outcome.UNKNOWN), (("", ""), Outcome.UNKNOWN),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assertEqual(map_outcome(*args), expected)

    def test_unknown_status_is_never_treated_as_paid(self):
        self.assertNotEqual(map_outcome("settlement_pending_review", ""), Outcome.PAID)


class SignatureTests(SimpleTestCase):
    def payload(self, **kw):
        base = {"order_id": "PAY-1", "status_code": "200", "gross_amount": "1200000.00"}
        base["signature_key"] = compute_signature("PAY-1", "200", "1200000.00", "test-server-key")
        return {**base, **kw}

    def test_valid_and_uppercase_signature(self):
        self.assertTrue(gw().verify_notification(self.payload()))
        self.assertTrue(gw().verify_notification(self.payload(signature_key=self.payload()["signature_key"].upper())))

    def test_tampered_fields_rejected(self):
        for field, value in (("gross_amount", "1.00"), ("order_id", "PAY-2"), ("status_code", "201")):
            with self.subTest(field=field):
                self.assertFalse(gw().verify_notification(self.payload(**{field: value})))

    def test_missing_or_wrong_type_rejected(self):
        self.assertFalse(gw().verify_notification({}))
        self.assertFalse(gw().verify_notification(self.payload(signature_key="")))
        self.assertFalse(gw().verify_notification(self.payload(gross_amount=1200000)))
        self.assertFalse(gw().verify_notification(self.payload(signature_key=None)))

    @override_settings(MIDTRANS_SERVER_KEY="")
    def test_no_server_key_never_verifies(self):
        self.assertFalse(gw().verify_notification(self.payload()))

    def test_formula_is_sha512_of_concatenation(self):
        import hashlib
        self.assertEqual(compute_signature("a", "200", "10.00", "k"), hashlib.sha512(b"a20010.00k").hexdigest())


class CreateTransactionTests(SimpleTestCase):
    def call(self, **kw):
        args = dict(order_id="PAY-HTL-ABC-123456", amount=Decimal("1200000.00"), customer_name="Budi", customer_email="b@x.com",
                    customer_phone="", description="Reservasi HTL-ABC", expires_at=NOW + timedelta(minutes=59, seconds=10), now=NOW)
        args.update(kw)
        return gw().create_transaction(**args)

    def test_request_shape(self):
        with mock.patch(PATCH, return_value=resp(201, {"token": "tok", "redirect_url": "https://x"})) as m:
            charge = self.call()
        self.assertEqual((charge.token, charge.redirect_url), ("tok", "https://x"))
        (method, url), kw = m.call_args.args, m.call_args.kwargs
        self.assertEqual((method, url), ("POST", "https://app.sandbox.midtrans.com/snap/v1/transactions"))
        self.assertEqual(kw["headers"]["Authorization"], "Basic " + base64.b64encode(b"test-server-key:").decode())
        body = kw["json"]
        self.assertEqual(body["transaction_details"], {"order_id": "PAY-HTL-ABC-123456", "gross_amount": 1200000})
        item = body["item_details"][0]
        self.assertEqual((item["price"], item["quantity"]), (1200000, 1))  # jumlah item == gross_amount
        self.assertLessEqual(len(item["name"]), 50)
        self.assertNotIn("phone", body["customer_details"])  # field kosong tidak dikirim
        expiry = body["expiry"]
        self.assertRegex(expiry["start_time"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \+0700$")
        self.assertEqual(expiry["start_time"], "2026-11-01 10:00:00 +0700")
        self.assertEqual((expiry["unit"], expiry["duration"]), ("minute", 60))  # 59m10s dibulatkan ke atas
        self.assertTrue(kw["timeout"] > 0)

    @override_settings(MIDTRANS_IS_PRODUCTION=True)
    def test_production_url(self):
        with mock.patch(PATCH, return_value=resp(201, {"token": "t"})) as m:
            self.call()
        self.assertEqual(m.call_args.args[1], "https://app.midtrans.com/snap/v1/transactions")

    def test_order_id_within_midtrans_limits(self):
        # Batas Midtrans: maks 50 karakter, hanya huruf/angka dan - _ ~ .
        from apps.payments.services.payments import _new_code
        from types import SimpleNamespace
        from unittest import mock as _m
        with _m.patch("apps.payments.services.payments.Payment") as P:
            P.objects.filter.return_value.exists.return_value = False
            code = _new_code(SimpleNamespace(reservation_code="HTL-ABCD2345"))
        self.assertLessEqual(len(code), 50)
        self.assertRegex(code, r"^[A-Za-z0-9\-_~.]+$")

    def test_error_mapping(self):
        cases = [
            (resp(400, {"error_messages": ["order_id sudah dipakai"]}), GatewayRejected),
            (resp(401, {}), GatewayAuthError), (resp(403, {}), GatewayAuthError),
            (resp(500, {}), GatewayTransient), (resp(503, {}), GatewayTransient),
            (resp(201, {"no_token": True}), GatewayRejected),
        ]
        for response, exc in cases:
            with self.subTest(status=response.status_code), mock.patch(PATCH, return_value=response):
                with self.assertRaises(exc):
                    self.call()

    def test_network_errors_are_transient(self):
        for err in (requests.Timeout(), requests.ConnectionError()):
            with self.subTest(err=type(err).__name__), mock.patch(PATCH, side_effect=err):
                with self.assertRaises(GatewayTransient):
                    self.call()

    def test_non_json_body_is_transient(self):
        bad = mock.Mock(status_code=200)
        bad.json.side_effect = ValueError()
        with mock.patch(PATCH, return_value=bad), self.assertRaises(GatewayTransient):
            self.call()

    @override_settings(MIDTRANS_SERVER_KEY="")
    def test_missing_key_is_auth_error_without_network_call(self):
        with mock.patch(PATCH) as m, self.assertRaises(GatewayAuthError):
            self.call()
        m.assert_not_called()


class StatusTests(SimpleTestCase):
    def test_parses_status(self):
        body = {"order_id": "PAY-1", "transaction_status": "settlement", "gross_amount": "1200000.00",
                "payment_type": "gopay", "transaction_id": "t-1", "fraud_status": "accept", "status_code": "200"}
        with mock.patch(PATCH, return_value=resp(200, body)) as m:
            gs = gw().get_status("PAY-1")
        self.assertEqual(m.call_args.args, ("GET", "https://api.sandbox.midtrans.com/v2/PAY-1/status"))
        self.assertEqual((gs.outcome, gs.amount, gs.payment_type, gs.transaction_id), (Outcome.PAID, Decimal("1200000.00"), "gopay", "t-1"))

    def test_not_found_variants(self):
        for response in (resp(200, {"status_code": "404", "status_message": "Transaction doesn't exist."}),
                         resp(404, {"status_code": "404"}), resp(404, {})):
            with self.subTest(status=response.status_code), mock.patch(PATCH, return_value=response):
                with self.assertRaises(GatewayNotFound):
                    gw().get_status("PAY-X")

    def test_garbled_status_is_transient_not_paid(self):
        with mock.patch(PATCH, return_value=resp(200, {"status_code": "500", "foo": "bar"})), self.assertRaises(GatewayTransient):
            gw().get_status("PAY-1")

    def test_missing_amount_is_none(self):
        with mock.patch(PATCH, return_value=resp(200, {"transaction_status": "pending"})):
            self.assertIsNone(gw().get_status("PAY-1").amount)


class RefundExpireTests(SimpleTestCase):
    def test_refund_success_and_request(self):
        with mock.patch(PATCH, return_value=resp(200, {"status_code": "200", "refund_chargeback_id": 7, "transaction_status": "refund"})) as m:
            r = gw().refund(order_id="PAY-1", amount=Decimal("600000.00"), refund_key="RF-abc", reason="x" * 300)
        self.assertEqual(r.refund_id, "7")
        self.assertEqual(m.call_args.args, ("POST", "https://api.sandbox.midtrans.com/v2/PAY-1/refund"))
        body = m.call_args.kwargs["json"]
        self.assertEqual((body["refund_key"], body["amount"]), ("RF-abc", 600000))
        self.assertLessEqual(len(body["reason"]), 255)

    def test_refund_codes(self):
        dup = resp(200, {"status_code": "406", "status_message": "Duplicate refund ID"})
        with mock.patch(PATCH, return_value=dup):
            self.assertEqual(gw().refund(order_id="P", amount=1, refund_key="k", reason="r").detail, "duplicate_refund_key")
        for code, exc in (("412", GatewayRejected), ("414", GatewayRejected), ("404", GatewayNotFound)):
            with self.subTest(code=code), mock.patch(PATCH, return_value=resp(200, {"status_code": code})):
                with self.assertRaises(exc):
                    gw().refund(order_id="P", amount=1, refund_key="k", reason="r")

    def test_expire_codes(self):
        for code in ("200", "407"):
            with self.subTest(code=code), mock.patch(PATCH, return_value=resp(200, {"status_code": code})):
                gw().expire("PAY-1")
        with mock.patch(PATCH, return_value=resp(200, {"status_code": "412"})), self.assertRaises(GatewayRejected):
            gw().expire("PAY-1")
        with mock.patch(PATCH, return_value=resp(200, {"status_code": "404"})), self.assertRaises(GatewayNotFound):
            gw().expire("PAY-1")

    def test_refundable_methods_match_midtrans_docs(self):
        g = gw()
        for ok in ("credit_card", "gopay", "shopeepay", "dana", "ovo", "qris", "kredivo", "akulaku"):
            self.assertTrue(g.supports_refund(ok), ok)
        for no in ("bank_transfer", "echannel", "cstore", "permata", "", "unknown"):
            self.assertFalse(g.supports_refund(no), no)
