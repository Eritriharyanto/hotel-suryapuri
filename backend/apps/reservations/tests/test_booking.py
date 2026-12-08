from datetime import timedelta
from decimal import Decimal as D

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.promotions.models import Promotion
from apps.reservations.errors import EmailNotVerified, RoomsUnavailable
from apps.reservations.models import PromotionUsage, Reservation, ReservationRoom
from apps.reservations.services import booking

from .base import ResvTestCase, book, day, verified_user
from apps.accounts.models import User


def promo(code="HEMAT10", **kw):
    data = dict(code=code, name="Hemat", discount_type="percent", discount_value=D("10"),
                start_date=day(-1), end_date=day(30), quota=None, minimum_transaction=0)
    data.update(kw)
    return Promotion.objects.create(**data)


class CreateReservationTests(ResvTestCase):
    def test_success_price_snapshot_and_hold(self):
        r = book(self.user, self.std, day(10), day(13), qty=2, guests=3)
        self.assertEqual(r.status, "waiting_payment")
        self.assertEqual(r.nights, 3)
        self.assertEqual(r.subtotal, D("3000000"))
        self.assertEqual((r.tax, r.service_charge, r.total_price), (D("300000"), D("300000"), D("3600000")))
        self.assertTrue(r.reservation_code.startswith("HTL-") and len(r.reservation_code) == 12)
        self.assertAlmostEqual((r.hold_expires_at - timezone.now()).total_seconds(), 3600, delta=30)
        rooms = list(ReservationRoom.objects.filter(reservation=r).order_by("room__room_number"))
        self.assertEqual([x.guests for x in rooms], [2, 1])  # tamu dibagi sesuai kapasitas
        self.assertEqual({x.room.room_number for x in rooms}, {"101", "102"})
        self.assertTrue(all(x.price_per_night == D("500000") for x in rooms))

    def test_snapshot_survives_price_change(self):
        r = book(self.user, self.std, day(10), day(12))
        self.std.price_per_night = D("999999"); self.std.save()
        r.refresh_from_db()
        self.assertEqual(r.subtotal, D("1000000"))

    def test_validation_errors(self):
        cases = [
            (day(-1), day(1), 1),   # check-in masa lalu
            (day(5), day(5), 1),    # 0 malam
            (day(5), day(4), 1),    # check-out sebelum check-in
            (day(5), day(40), 1),   # lewat max_nights (30)
            (day(400), day(402), 1),  # terlalu jauh
        ]
        for a, b, g in cases:
            with self.subTest(a=a, b=b), self.assertRaises(ValidationError):
                book(self.user, self.std, a, b, guests=g)
        with self.assertRaises(ValidationError):
            book(self.user, self.std, day(5), day(6), guests=3)            # melebihi kapasitas 1 kamar
        with self.assertRaises(ValidationError):
            book(self.user, self.std, day(5), day(6), qty=2, guests=1)     # < 1 tamu per kamar
        self.assertFalse(Reservation.objects.exists())

    def test_unknown_or_inactive_room_type_rejected(self):
        self.std.status = "inactive"; self.std.save()
        with self.assertRaises(ValidationError):
            book(self.user, self.std, day(5), day(6))

    def test_overlap_unavailable_and_nothing_persisted(self):
        book(self.user, self.dlx, day(10), day(12))
        other = verified_user("b@example.com")
        with self.assertRaises(RoomsUnavailable):
            book(other, self.dlx, day(11), day(13))
        self.assertEqual(Reservation.objects.count(), 1)
        book(other, self.dlx, day(12), day(14))  # berurutan: boleh

    def test_not_enough_rooms_for_quantity(self):
        with self.assertRaises(RoomsUnavailable):
            book(self.user, self.dlx, day(5), day(6), qty=2, guests=2)

    def test_unverified_email_cannot_book(self):
        u = User.objects.create_user(email="new@example.com", password="x", name="N")
        with self.assertRaises(EmailNotVerified):
            book(u, self.std, day(5), day(6))

    def test_expired_hold_does_not_block_new_booking(self):
        r = book(self.user, self.dlx, day(10), day(12))
        Reservation.objects.filter(pk=r.pk).update(hold_expires_at=timezone.now() - timedelta(minutes=5))
        other = verified_user("b@example.com")
        book(other, self.dlx, day(10), day(12))
        r.refresh_from_db()
        self.assertEqual(r.status, "expired")  # disapu di dalam transaksi booking

    def test_idempotency_key_replays_same_reservation(self):
        kw = dict(user=self.user, idempotency_key="same-key-0001", check_in=day(5), check_out=day(6),
                  guest_count=1, items=[{"room_type": self.std.pk, "quantity": 1}])
        a, created_a = booking.create_reservation(**kw)
        b, created_b = booking.create_reservation(**kw)
        self.assertEqual((a.pk, created_a, created_b), (b.pk, True, False))
        self.assertEqual(Reservation.objects.count(), 1)

    def test_promo_applied_and_quota_claimed_then_released_on_cancel(self):
        p = promo(quota=1)
        r = book(self.user, self.std, day(10), day(12), promo="hemat10")  # kode case-insensitive
        self.assertEqual(r.discount, D("100000"))
        self.assertEqual(r.total_price, D("900000") + D("90000") + D("90000"))
        p.refresh_from_db()
        self.assertEqual(p.used_count, 1)
        other = verified_user("b@example.com")
        with self.assertRaises(ValidationError):
            book(other, self.std, day(10), day(12), promo="HEMAT10")  # kuota habis
        from apps.reservations.services.transitions import transition
        transition(r.pk, "cancelled")
        p.refresh_from_db()
        self.assertEqual(p.used_count, 0)
        book(other, self.std, day(10), day(12), promo="HEMAT10")  # kuota kembali

    def test_promo_rules(self):
        promo("EXPIRED", end_date=day(-1))
        promo("MIN", minimum_transaction=D("5000000"))
        promo("OFF", status="inactive")
        for code in ("EXPIRED", "MIN", "OFF", "NOPE"):
            with self.subTest(code=code), self.assertRaises(ValidationError):
                book(self.user, self.std, day(10), day(11), promo=code)
        self.assertEqual(Promotion.objects.filter(used_count__gt=0).count(), 0)

    def test_promo_per_user_limit(self):
        promo(per_user_limit=1)
        book(self.user, self.std, day(10), day(11), promo="HEMAT10")
        with self.assertRaises(ValidationError):
            book(self.user, self.std, day(20), day(21), promo="HEMAT10")
        self.assertEqual(PromotionUsage.objects.count(), 1)

    def test_failed_booking_rolls_back_promo_claim(self):
        p = promo()
        with self.assertRaises(RoomsUnavailable):
            book(self.user, self.dlx, day(5), day(6), qty=2, guests=2, promo="HEMAT10")
        p.refresh_from_db()
        self.assertEqual(p.used_count, 0)
