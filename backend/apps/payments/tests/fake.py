"""Gateway palsu HANYA untuk test dan simulasi lokal. Tidak pernah dipakai di production
(settings.prod menolak start jika PAYMENT_GATEWAY_CLASS menunjuk ke modul tests)."""
import json
import os
from decimal import Decimal

from apps.payments.gateways.base import (
    Charge, GatewayAuthError, GatewayNotFound, GatewayRejected, GatewayStatus, GatewayTransient, PaymentGateway,
    RefundResult,
)
from apps.payments.gateways.midtrans import compute_signature, map_outcome

SERVER_KEY = "fake-server-key"
REFUNDABLE = {"credit_card", "gopay", "shopeepay", "qris"}


class FakeGateway(PaymentGateway):
    """Menyimpan 'transaksi' di memori proses. Perilaku kegagalan diatur lewat atribut kelas (lihat reset())."""

    name = "fake"
    _orders: dict = {}
    calls: list = []
    create_error = None      # exception yang dilempar create_transaction
    status_error = None      # exception yang dilempar get_status
    refund_error = None      # exception yang dilempar refund
    expire_error = None

    # ---- penyimpanan (dioverride oleh FileBackedFakeGateway)
    def _all(self):
        return type(self)._orders

    def _save(self, orders):
        type(self)._orders = orders

    @classmethod
    def reset(cls):
        cls._orders, cls.calls = {}, []
        cls.create_error = cls.status_error = cls.refund_error = cls.expire_error = None

    # ---- kontrol dari test/simulator
    @classmethod
    def set_status(cls, order_id, raw_status, amount, *, payment_type="gopay", fraud_status="accept", transaction_id=None):
        gw = cls()
        orders = gw._all()
        order = orders.setdefault(order_id, {})
        order.update(raw_status=raw_status, amount=str(Decimal(amount).quantize(Decimal("0.01"))), payment_type=payment_type,
                     fraud_status=fraud_status, transaction_id=transaction_id or order.get("transaction_id") or f"trx-{order_id}")
        gw._save(orders)

    @classmethod
    def notification(cls, order_id, raw_status, amount, *, payment_type="gopay", fraud_status="accept", transaction_id=None,
                     status_code="200", signature=None):
        gross = f"{Decimal(amount):.2f}"
        return {
            "order_id": order_id, "status_code": status_code, "gross_amount": gross, "transaction_status": raw_status,
            "fraud_status": fraud_status, "payment_type": payment_type,
            "transaction_id": transaction_id or f"trx-{order_id}", "transaction_time": "2026-10-10 10:00:00",
            "signature_key": signature or compute_signature(order_id, status_code, gross, SERVER_KEY),
        }

    # ---- kontrak PaymentGateway
    def create_transaction(self, *, order_id, amount, customer_name, customer_email, customer_phone, description, expires_at, now):
        type(self).calls.append(("create", order_id, str(amount)))
        if self.create_error:
            raise self.create_error
        return Charge(token=f"tok-{order_id}", redirect_url=f"https://pay.fake.test/{order_id}")

    def get_status(self, order_id):
        type(self).calls.append(("status", order_id))
        if self.status_error:
            raise self.status_error
        order = self._all().get(order_id)
        if order is None or "raw_status" not in order:
            raise GatewayNotFound(order_id)
        return GatewayStatus(
            order_id=order_id, outcome=map_outcome(order["raw_status"], order.get("fraud_status", "")),
            raw_status=order["raw_status"], amount=Decimal(order["amount"]), payment_type=order.get("payment_type", ""),
            transaction_id=order.get("transaction_id", ""), fraud_status=order.get("fraud_status", ""),
        )

    def verify_notification(self, payload):
        try:
            expected = compute_signature(payload["order_id"], payload["status_code"], payload["gross_amount"], SERVER_KEY)
        except KeyError:
            return False
        return payload.get("signature_key") == expected

    def expire(self, order_id):
        type(self).calls.append(("expire", order_id))
        if self.expire_error:
            raise self.expire_error

    def refund(self, *, order_id, amount, refund_key, reason):
        type(self).calls.append(("refund", order_id, str(amount), refund_key))
        if self.refund_error:
            raise self.refund_error
        orders = self._all()
        order = orders.setdefault(order_id, {})
        keys = order.setdefault("refund_keys", [])
        if refund_key in keys:
            return RefundResult(refund_id="", detail="duplicate_refund_key")
        keys.append(refund_key)
        total = Decimal(order.get("refunded", "0")) + Decimal(amount)
        order["refunded"] = str(total)
        order["raw_status"] = "refund" if total >= Decimal(order.get("amount", "0")) else "partial_refund"
        self._save(orders)
        return RefundResult(refund_id=f"rf-{len(keys)}-{order_id}", detail=order["raw_status"])

    def supports_refund(self, payment_method):
        return payment_method in REFUNDABLE


class FileBackedFakeGateway(FakeGateway):
    """Seperti FakeGateway tetapi state disimpan di berkas JSON, sehingga bisa dipakai lintas proses
    (server dev + perintah `dev_simulate_payment`). Hanya untuk pengembangan lokal tanpa akun Midtrans."""

    name = "fake"
    path = os.environ.get("FAKE_GATEWAY_STATE", "/tmp/hotel_fake_gateway.json")

    def _all(self):
        try:
            with open(self.path) as fh:
                return json.load(fh)
        except (FileNotFoundError, ValueError):
            return {}

    def _save(self, orders):
        tmp = f"{self.path}.tmp"
        with open(tmp, "w") as fh:
            json.dump(orders, fh)
        os.replace(tmp, self.path)

    def create_transaction(self, **kw):
        charge = super().create_transaction(**kw)
        return charge
