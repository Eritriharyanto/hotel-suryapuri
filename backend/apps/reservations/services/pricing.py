"""Seluruh perhitungan harga. Decimal saja (tidak pernah float); dibulatkan ke Rupiah."""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")


def money(value) -> Decimal:
    """Bulatkan ke Rupiah penuh (half-up), tersimpan sebagai 2 desimal."""
    return Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Line:
    room_type: object
    quantity: int
    price_per_night: Decimal
    nights: int

    @property
    def subtotal(self) -> Decimal:
        return money(self.price_per_night * self.quantity * self.nights)


@dataclass(frozen=True)
class Quote:
    nights: int
    lines: list = field(default_factory=list)
    subtotal: Decimal = ZERO
    discount: Decimal = ZERO
    tax: Decimal = ZERO
    service_charge: Decimal = ZERO
    total: Decimal = ZERO
    tax_rate: Decimal = ZERO
    service_rate: Decimal = ZERO
    promotion: object = None


def subtotal_of(lines) -> Decimal:
    return sum((line.subtotal for line in lines), ZERO)


def discount_for(promotion, subtotal: Decimal) -> Decimal:
    if promotion is None:
        return ZERO
    if promotion.discount_type == "percent":
        amount = money(subtotal * promotion.discount_value / Decimal(100))
        if promotion.max_discount is not None:
            amount = min(amount, promotion.max_discount)
    else:
        amount = promotion.discount_value
    return money(min(amount, subtotal))  # diskon tidak pernah melebihi subtotal


def calculate(*, nights, lines, hotel_settings, promotion=None) -> Quote:
    subtotal = subtotal_of(lines)
    discount = discount_for(promotion, subtotal)
    base = subtotal - discount
    tax = money(base * hotel_settings.tax_rate / Decimal(100))
    service = money(base * hotel_settings.service_rate / Decimal(100))
    return Quote(
        nights=nights,
        lines=list(lines),
        subtotal=subtotal,
        discount=discount,
        tax=tax,
        service_charge=service,
        total=base + tax + service,
        tax_rate=hotel_settings.tax_rate,
        service_rate=hotel_settings.service_rate,
        promotion=promotion,
    )
