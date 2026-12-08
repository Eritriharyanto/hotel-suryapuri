"""Kontrak payment gateway. Menambah gateway (Xendit, dll.) = membuat satu kelas baru yang memenuhi kontrak ini."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum


class GatewayError(Exception):
    """Dasar semua kegagalan gateway."""


class GatewayTransient(GatewayError):
    """Gangguan sementara (timeout, 5xx, jaringan). Aman dicoba ulang."""


class GatewayRejected(GatewayError):
    """Gateway menolak permintaan secara definitif. Mengulang tidak akan membantu."""

    def __init__(self, code, message=""):
        super().__init__(f"{code}: {message}")
        self.code = str(code)
        self.message = message


class GatewayNotFound(GatewayError):
    """Transaksi belum/tidak ada di gateway (mis. pelanggan belum membuka halaman bayar)."""


class GatewayAuthError(GatewayError):
    """Kredensial salah (konfigurasi). Tidak ada gunanya mencoba ulang."""


class Outcome(str, Enum):
    PAID = "paid"
    PENDING = "pending"
    CHALLENGE = "challenge"          # ditahan fraud detection, menunggu keputusan manual
    FAILED = "failed"
    EXPIRED = "expired"
    REFUNDED = "refunded"
    PARTIAL_REFUND = "partial_refund"
    CHARGEBACK = "chargeback"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Charge:
    token: str
    redirect_url: str


@dataclass(frozen=True)
class GatewayStatus:
    order_id: str
    outcome: Outcome
    raw_status: str
    amount: Decimal | None = None
    payment_type: str = ""
    transaction_id: str = ""
    fraud_status: str = ""


@dataclass(frozen=True)
class RefundResult:
    refund_id: str = ""
    detail: str = ""


class PaymentGateway(ABC):
    name: str

    @abstractmethod
    def create_transaction(self, *, order_id, amount, customer_name, customer_email, customer_phone,
                           description, expires_at, now) -> Charge: ...

    @abstractmethod
    def get_status(self, order_id) -> GatewayStatus:
        """Sumber kebenaran status pembayaran. GatewayNotFound jika transaksi belum ada."""

    @abstractmethod
    def verify_notification(self, payload: dict) -> bool:
        """True jika notifikasi benar-benar berasal dari gateway (signature valid)."""

    @abstractmethod
    def expire(self, order_id) -> None:
        """Matikan transaksi pending di gateway. GatewayNotFound jika belum ada; GatewayRejected jika tak bisa diubah."""

    @abstractmethod
    def refund(self, *, order_id, amount, refund_key, reason) -> RefundResult: ...

    @abstractmethod
    def supports_refund(self, payment_method: str) -> bool:
        """Apakah metode bayar ini bisa direfund lewat API gateway (selain itu: refund manual)."""
