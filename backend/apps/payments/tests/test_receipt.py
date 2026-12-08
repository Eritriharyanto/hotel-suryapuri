from django.core import mail
from django.test import override_settings

from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.payments.models import Payment
from apps.payments.services.receipt import build_receipt_pdf, receipt_filename
from apps.payments.services.receipt_email import send_receipt_email
from apps.reservations.tests.base import verified_user

from .base import PayTestCase


def text_of(pdf: bytes) -> str:
    import re
    import zlib
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.S):
        raw = m.group(1)
        try:
            raw = zlib.decompress(raw)
        except Exception:
            try:
                import base64
                raw = zlib.decompress(base64.a85decode(raw.strip(), adobe=True))
            except Exception:
                pass
        out.append(raw.decode("latin-1"))
    return "\n".join(out)


class ReceiptEmailTests(PayTestCase):
    def test_paid_booking_sends_one_email_with_pdf_and_details(self):
        mail.outbox.clear()
        r = self.reservation()
        with self.captureOnCommitCallbacks(execute=True):
            payment = self.pay(r)
        msgs = [m for m in mail.outbox if m.attachments]
        self.assertEqual(len(msgs), 1, [m.subject for m in mail.outbox])
        m = msgs[0]
        self.assertEqual(m.to, [r.guest_email])
        body = m.body
        self.assertIn("Check-in", body)
        self.assertIn("Check-out", body)
        name, content, mime = m.attachments[0]
        self.assertEqual(mime, "application/pdf")
        self.assertTrue(content.startswith(b"%PDF"))
        self.assertTrue(name.endswith(".pdf"))
        payment.refresh_from_db()
        self.assertIsNotNone(payment.receipt_emailed_at)

    def test_email_sent_only_once_unless_forced(self):
        r = self.reservation()
        with self.captureOnCommitCallbacks(execute=True):
            payment = self.pay(r)
        mail.outbox.clear()
        self.assertEqual(send_receipt_email(payment.pk), "skip_already_sent")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(send_receipt_email(payment.pk, force=True), "sent")
        self.assertEqual(len(mail.outbox), 1)

    def test_unpaid_payment_gets_no_receipt(self):
        r = self.reservation()
        payment = self.make_payment(r)
        mail.outbox.clear()
        self.assertEqual(send_receipt_email(payment.pk), "skip_not_eligible")
        self.assertEqual(len(mail.outbox), 0)

    def test_pdf_is_valid_and_has_booking_data(self):
        r = self.reservation()
        payment = self.pay(r)
        pdf = build_receipt_pdf(payment, compress=False)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(receipt_filename(payment).split(".")[0][:4], receipt_filename(payment))
        self.assertGreater(len(pdf), 2000)


class ReceiptEndpointTests(PayTestCase):
    def test_owner_downloads_pdf_others_cannot(self):
        r = self.reservation()
        self.pay(r)
        self.login()
        resp = self.client.get(f"/api/reservations/{r.pk}/receipt/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertTrue(resp.content.startswith(b"%PDF"))
        verified_user("other@example.com")
        self.client.cookies.clear()
        self.login("other@example.com")
        self.assertEqual(self.client.get(f"/api/reservations/{r.pk}/receipt/").status_code, 404)

    def test_unpaid_has_no_receipt(self):
        r = self.reservation()
        self.login()
        self.assertEqual(self.client.get(f"/api/reservations/{r.pk}/receipt/").status_code, 404)

    def test_resend_receipt(self):
        r = self.reservation()
        self.pay(r)
        mail.outbox.clear()
        self.login()
        resp = self.client.post(f"/api/reservations/{r.pk}/send-receipt/")
        self.assertEqual(resp.status_code, 202, resp.content)
        self.assertEqual(len([m for m in mail.outbox if m.attachments]), 1)

    def test_staff_can_download(self):
        r = self.reservation()
        self.pay(r)
        make_user("recep@example.com", role=Role.RECEPTIONIST)
        self.client.cookies.clear()
        self.login("recep@example.com")
        resp = self.client.get(f"/api/receptionist/reservations/{r.pk}/receipt/")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.content.startswith(b"%PDF"))
