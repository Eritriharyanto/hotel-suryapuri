"""Simulasi pembayaran untuk PENGEMBANGAN LOKAL tanpa akun Midtrans.

Hanya jalan jika DEBUG=True dan PAYMENT_GATEWAY_CLASS=apps.payments.tests.fake.FileBackedFakeGateway.
Perintah ini meniru yang dilakukan Midtrans: mengubah status transaksi di 'gateway', lalu mengirim notifikasi
bertanda tangan ke penanganan webhook yang SAMA dengan yang dipakai production (verifikasi + Status API + idempotensi)."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.payments.models import Payment
from apps.payments.services.webhook import handle_notification
from apps.payments.tests.fake import FileBackedFakeGateway

STATUSES = ["settlement", "pending", "deny", "cancel", "expire", "capture"]


class Command(BaseCommand):
    help = "Simulasikan hasil pembayaran dari gateway (hanya development + FileBackedFakeGateway)."

    def add_arguments(self, parser):
        parser.add_argument("payment_code")
        parser.add_argument("status", choices=STATUSES)
        parser.add_argument("--method", default="gopay", help="payment_type, mis. gopay, bank_transfer, credit_card")
        parser.add_argument("--no-webhook", action="store_true", help="hanya ubah status gateway (uji jalur sync/rekonsiliasi)")

    def handle(self, *args, **o):
        if not settings.DEBUG or settings.PAYMENT_GATEWAY_CLASS != "apps.payments.tests.fake.FileBackedFakeGateway":
            raise CommandError("Hanya untuk development: set DEBUG=True dan PAYMENT_GATEWAY_CLASS=apps.payments.tests.fake.FileBackedFakeGateway.")
        payment = Payment.objects.filter(payment_code=o["payment_code"]).first()
        if payment is None:
            raise CommandError("payment_code tidak ditemukan.")
        FileBackedFakeGateway.set_status(payment.payment_code, o["status"], payment.amount, payment_type=o["method"])
        self.stdout.write(f"Status gateway {payment.payment_code} -> {o['status']}")
        if o["no_webhook"]:
            return
        payload = FileBackedFakeGateway.notification(payment.payment_code, o["status"], payment.amount, payment_type=o["method"])
        status, result = handle_notification(payload)
        self.stdout.write(f"Webhook: HTTP {status} / {result}")
