from django.conf import settings
from django.utils.module_loading import import_string

from .base import PaymentGateway


def get_gateway() -> PaymentGateway:
    """Gateway aktif dibaca dari settings.PAYMENT_GATEWAY_CLASS (tanpa cache, agar mudah di-override di test)."""
    return import_string(settings.PAYMENT_GATEWAY_CLASS)()
