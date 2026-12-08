"""Adapter Midtrans. Dicocokkan dengan dokumentasi resmi Midtrans (docs.midtrans.com), kecuali yang ditandai BELUM TERVERIFIKASI:

- Snap: POST {app.sandbox.|app.}midtrans.com/snap/v1/transactions, Basic auth (ServerKey + ":" di-base64),
  order_id maks 50 karakter [A-Za-z0-9 - _ ~ .] dan hanya boleh dipakai sekali, gross_amount integer, respons 201 {token, redirect_url}.
- Expiry kustom: {"start_time": "YYYY-MM-DD HH:MM:SS +0700", "unit": "minute|hour|day", "duration": n}.
- Signature notifikasi: SHA512(order_id + status_code + gross_amount + ServerKey).
  BELUM TERVERIFIKASI dari halaman dokumentasi yang dapat dibuka saat pengembangan (rumus ini sesuai library resmi Midtrans
  setahu kami). Karena itu signature hanya filter awal: status SELALU diverifikasi ulang lewat Status API. Uji di sandbox
  sebelum production; jika notifikasi asli ditolak ("webhook_invalid_signature" di log), periksa rumus ini terlebih dulu.
- Status: GET {api.sandbox.|api.}midtrans.com/v2/{order_id}/status, gross_amount string "10000.00".
- Refund: POST /v2/{order_id}/refund {refund_key, amount, reason}; hanya untuk transaksi settlement;
  metode yang didukung: kartu kredit, GoPay, ShopeePay, DANA, OVO, QRIS, Kredivo, Akulaku (transfer bank/VA tidak ada di daftar).
- Expire: POST /v2/{order_id}/expire (respons 200/407 = sukses, 412 = status tidak dapat diubah).
- Refund: kode 200 sukses, 406 "Duplicate refund ID", 412 status tidak dapat diubah, 414 nominal tidak valid.
"""
import base64
import hashlib
import hmac
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import requests
from django.conf import settings

from .base import (
    Charge, GatewayAuthError, GatewayNotFound, GatewayRejected, GatewayStatus, GatewayTransient, Outcome,
    PaymentGateway, RefundResult,
)

logger = logging.getLogger("payments.events")
WIB = ZoneInfo("Asia/Jakarta")

# Dari daftar "Supported Payment Methods" pada dokumentasi Refund. Metode di luar daftar -> refund manual.
# Nilai payment_type disesuaikan dengan yang dikirim Midtrans; yang tidak dikenali otomatis jatuh ke jalur manual (aman).
REFUNDABLE_PAYMENT_TYPES = {"credit_card", "gopay", "shopeepay", "dana", "ovo", "qris", "kredivo", "akulaku"}


def map_outcome(transaction_status: str, fraud_status: str = "") -> Outcome:
    ts, fs = (transaction_status or "").lower(), (fraud_status or "").lower()
    if ts == "capture":
        if fs == "accept" or fs == "":
            return Outcome.PAID
        if fs == "challenge":
            return Outcome.CHALLENGE
        return Outcome.FAILED  # deny
    if ts == "settlement":
        return Outcome.PAID
    if ts in ("pending", "authorize"):
        return Outcome.PENDING
    if ts in ("deny", "cancel", "failure"):
        return Outcome.FAILED
    if ts == "expire":
        return Outcome.EXPIRED
    if ts == "refund":
        return Outcome.REFUNDED
    if ts == "partial_refund":
        return Outcome.PARTIAL_REFUND
    if ts == "chargeback":
        return Outcome.CHARGEBACK
    return Outcome.UNKNOWN


def compute_signature(order_id, status_code, gross_amount, server_key) -> str:
    return hashlib.sha512(f"{order_id}{status_code}{gross_amount}{server_key}".encode()).hexdigest()


class MidtransGateway(PaymentGateway):
    name = "midtrans"

    def __init__(self):
        self.server_key = settings.MIDTRANS_SERVER_KEY
        prod = settings.MIDTRANS_IS_PRODUCTION
        self.snap_url = "https://app.midtrans.com/snap/v1/transactions" if prod else "https://app.sandbox.midtrans.com/snap/v1/transactions"
        self.api_url = "https://api.midtrans.com" if prod else "https://api.sandbox.midtrans.com"
        self.timeout = settings.PAYMENT_HTTP_TIMEOUT

    # ------------------------------------------------------------ http
    def _headers(self):
        token = base64.b64encode(f"{self.server_key}:".encode()).decode()
        return {"Authorization": f"Basic {token}", "Accept": "application/json", "Content-Type": "application/json"}

    def _request(self, method, url, json=None):
        if not self.server_key:
            raise GatewayAuthError("MIDTRANS_SERVER_KEY belum dikonfigurasi.")
        try:
            resp = requests.request(method, url, headers=self._headers(), json=json, timeout=self.timeout)
        except requests.RequestException as exc:  # timeout, DNS, koneksi putus
            logger.warning("midtrans_unreachable method=%s error=%s", method, type(exc).__name__)
            raise GatewayTransient(type(exc).__name__)
        if resp.status_code in (401, 403):
            raise GatewayAuthError(f"HTTP {resp.status_code}")
        if resp.status_code >= 500:
            raise GatewayTransient(f"HTTP {resp.status_code}")
        try:
            body = resp.json()
        except ValueError:
            raise GatewayTransient(f"respons bukan JSON (HTTP {resp.status_code})")
        if not isinstance(body, dict):
            raise GatewayTransient("respons tidak terduga")
        return resp, body

    @staticmethod
    def _code(resp, body) -> str:
        """Midtrans mengirim kode di body (`status_code`); bila tidak ada, pakai kode HTTP."""
        return str(body.get("status_code") or resp.status_code)

    # ------------------------------------------------------------ interface
    def create_transaction(self, *, order_id, amount, customer_name, customer_email, customer_phone,
                           description, expires_at, now) -> Charge:
        minutes = max(1, int(-(-(expires_at - now).total_seconds() // 60)))  # pembulatan ke atas
        gross = int(Decimal(amount))
        customer = {"first_name": customer_name[:100], "email": customer_email, "phone": customer_phone}
        payload = {
            "transaction_details": {"order_id": order_id, "gross_amount": gross},
            "item_details": [{"id": order_id[:50], "price": gross, "quantity": 1, "name": description[:50]}],
            "customer_details": {k: v for k, v in customer.items() if v},  # field kosong tidak dikirim
            # start_time eksplisit agar hitung mundur dimulai sekarang (disarankan dokumentasi).
            "expiry": {"start_time": now.astimezone(WIB).strftime("%Y-%m-%d %H:%M:%S %z"), "unit": "minute", "duration": minutes},
        }
        resp, body = self._request("POST", self.snap_url, payload)
        if resp.status_code not in (200, 201) or "token" not in body:
            logger.error("midtrans_create_rejected http=%s", resp.status_code)
            raise GatewayRejected(resp.status_code, "; ".join(map(str, body.get("error_messages", [])))[:200])
        return Charge(token=body["token"], redirect_url=body.get("redirect_url", ""))

    def get_status(self, order_id) -> GatewayStatus:
        resp, body = self._request("GET", f"{self.api_url}/v2/{order_id}/status")
        if "transaction_status" not in body:
            if self._code(resp, body) == "404":
                raise GatewayNotFound(order_id)
            raise GatewayTransient(f"status tidak terbaca (code {self._code(resp, body)})")
        try:
            amount = Decimal(str(body["gross_amount"]))
        except (KeyError, InvalidOperation):
            amount = None
        return GatewayStatus(
            order_id=str(body.get("order_id", order_id)),
            outcome=map_outcome(body["transaction_status"], body.get("fraud_status", "")),
            raw_status=str(body["transaction_status"]),
            amount=amount,
            payment_type=str(body.get("payment_type", "")),
            transaction_id=str(body.get("transaction_id", "")),
            fraud_status=str(body.get("fraud_status", "")),
        )

    def verify_notification(self, payload: dict) -> bool:
        fields = [payload.get(k) for k in ("order_id", "status_code", "gross_amount", "signature_key")]
        if not all(isinstance(f, str) and f for f in fields) or not self.server_key:
            return False
        order_id, status_code, gross_amount, signature = fields
        expected = compute_signature(order_id, status_code, gross_amount, self.server_key)
        return hmac.compare_digest(expected, signature.lower())

    def expire(self, order_id) -> None:
        resp, body = self._request("POST", f"{self.api_url}/v2/{order_id}/expire")
        code = self._code(resp, body)
        if code in ("200", "407"):
            return
        if code == "404":
            raise GatewayNotFound(order_id)
        raise GatewayRejected(code, str(body.get("status_message", ""))[:200])

    def refund(self, *, order_id, amount, refund_key, reason) -> RefundResult:
        resp, body = self._request(
            "POST", f"{self.api_url}/v2/{order_id}/refund",
            {"refund_key": refund_key, "amount": int(Decimal(amount)), "reason": reason[:255]},
        )
        code = self._code(resp, body)
        if code == "200":
            return RefundResult(refund_id=str(body.get("refund_chargeback_id", "")), detail=str(body.get("transaction_status", "")))
        if code == "406":
            # "Duplicate refund ID": permintaan dengan refund_key yang sama sudah pernah berhasil diproses.
            return RefundResult(refund_id="", detail="duplicate_refund_key")
        if code == "404":
            raise GatewayNotFound(order_id)
        raise GatewayRejected(code, str(body.get("status_message", ""))[:200])

    def supports_refund(self, payment_method: str) -> bool:
        return payment_method in REFUNDABLE_PAYMENT_TYPES
