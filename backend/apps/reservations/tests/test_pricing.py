from decimal import Decimal as D
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.reservations.services import pricing

CFG = SimpleNamespace(tax_rate=D("10.00"), service_rate=D("10.00"))


def promo(kind="percent", value="10", max_discount=None):
    return SimpleNamespace(discount_type=kind, discount_value=D(value), max_discount=None if max_discount is None else D(max_discount))


def line(price="500000", qty=1, nights=2):
    return pricing.Line(SimpleNamespace(), qty, D(price), nights)


class PricingTests(SimpleTestCase):
    def test_basic_formula(self):
        q = pricing.calculate(nights=2, lines=[line()], hotel_settings=CFG)
        self.assertEqual((q.subtotal, q.discount, q.tax, q.service_charge, q.total),
                         (D("1000000"), D("0"), D("100000"), D("100000"), D("1200000")))

    def test_multiple_rooms_and_types(self):
        q = pricing.calculate(nights=3, lines=[line("500000", 2, 3), line("850000", 1, 3)], hotel_settings=CFG)
        self.assertEqual(q.subtotal, D("5550000"))

    def test_percent_discount_with_cap(self):
        q = pricing.calculate(nights=2, lines=[line()], hotel_settings=CFG, promotion=promo("percent", "50", "200000"))
        self.assertEqual(q.discount, D("200000"))
        self.assertEqual(q.total, D("800000") + D("80000") + D("80000"))

    def test_fixed_discount_never_exceeds_subtotal(self):
        q = pricing.calculate(nights=1, lines=[line(nights=1)], hotel_settings=CFG, promotion=promo("fixed", "9999999"))
        self.assertEqual((q.discount, q.total), (D("500000"), D("0")))

    def test_rounding_half_up_to_whole_rupiah(self):
        cfg = SimpleNamespace(tax_rate=D("11.00"), service_rate=D("0"))
        q = pricing.calculate(nights=1, lines=[line("1005", 1, 1)], hotel_settings=cfg)  # 110.55 -> 111
        self.assertEqual(q.tax, D("111"))
        self.assertEqual(q.total, q.subtotal - q.discount + q.tax + q.service_charge)

    def test_total_consistency_invariant(self):
        for price in ("333333", "123457", "999999"):
            q = pricing.calculate(nights=3, lines=[line(price, 2, 3)], hotel_settings=CFG, promotion=promo("percent", "15"))
            self.assertEqual(q.total, q.subtotal - q.discount + q.tax + q.service_charge)
