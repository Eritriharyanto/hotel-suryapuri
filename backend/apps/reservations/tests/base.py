from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.reservations.models import HotelSettings
from apps.reservations.services import booking
from apps.rooms.models import Room, RoomType

PW = "Tr0ub4dor-horse-battery"


def today():
    return timezone.localdate()


def day(offset):
    return today() + timedelta(days=offset)


def verified_user(email="cust@example.com", **kw):
    return User.objects.create_user(
        email=email, password=PW, name=kw.pop("name", "Cust"), email_verified_at=timezone.now(), **kw
    )


def make_inventory(standard=2, deluxe=1):
    std = RoomType.objects.create(name="Standard", capacity=2, price_per_night=Decimal("500000"))
    dlx = RoomType.objects.create(name="Deluxe", capacity=3, price_per_night=Decimal("850000"))
    rooms = {
        "std": [Room.objects.create(room_number=f"10{i}", room_type=std) for i in range(1, standard + 1)],
        "dlx": [Room.objects.create(room_number=f"20{i}", room_type=dlx) for i in range(1, deluxe + 1)],
    }
    return std, dlx, rooms


_counter = [0]


def book(user, room_type, check_in, check_out, *, qty=1, guests=1, promo=None, **kw):
    _counter[0] += 1
    return booking.create_reservation(
        user=user, idempotency_key=f"test-key-{_counter[0]:08d}", check_in=check_in, check_out=check_out,
        guest_count=guests, items=[{"room_type": room_type.pk, "quantity": qty}], promo_code=promo, **kw,
    )[0]


class ResvTestCase(APITestCase):
    def setUp(self):
        HotelSettings.get()
        self.user = verified_user()
        self.std, self.dlx, self.rooms = make_inventory()

    def login(self, email="cust@example.com"):
        r = self.client.post("/api/auth/login/", {"email": email, "password": PW}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
