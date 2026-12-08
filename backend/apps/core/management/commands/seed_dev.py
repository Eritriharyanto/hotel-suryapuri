"""Seed data DEVELOPMENT saja. Menolak berjalan jika DEBUG=False."""
import os
import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from datetime import date, timedelta

from apps.promotions.models import Promotion
from apps.reservations.models import Reservation
from apps.reservations.services import booking
from apps.reservations.services.transitions import transition
from apps.rooms.management.commands.seed_hotel_rooms import install_fixed_inventory
from apps.rooms.models import RoomType

class Command(BaseCommand):
    help = "Seed akun dan data kamar untuk development."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_dev hanya boleh dijalankan saat DEBUG=True (development).")

        password = os.environ.get("DEV_SEED_PASSWORD") or secrets.token_urlsafe(14)
        generated = "DEV_SEED_PASSWORD" not in os.environ

        created_any = False
        for email, name, role in [
            ("admin@example.com", "Admin Dev", Role.ADMIN),
            ("receptionist@example.com", "Receptionist Dev", Role.RECEPTIONIST),
            ("customer@example.com", "Customer Dev", Role.CUSTOMER),
        ]:
            user, created = User.objects.get_or_create(
                email=email, defaults={"name": name, "role": role, "is_superuser": role == Role.ADMIN}
            )
            if created:
                created_any = True
                user.set_password(password)
                user.email_verified_at = user.created_at
                user.save()

        # Kamar TETAP hotel (sama dengan production). Kamar contoh lama dinonaktifkan, tidak dihapus.
        install_fixed_inventory()

        self._seed_promo_and_reservations()
        self.stdout.write(self.style.SUCCESS("Seed development selesai."))
        self.stdout.write("Akun: admin@example.com, receptionist@example.com, customer@example.com")
        if created_any:
            self.stdout.write(
                "Password (HANYA UNTUK DEVELOPMENT): "
                + (password if generated else "nilai DEV_SEED_PASSWORD Anda")
            )
        else:
            self.stdout.write("Akun sudah ada; password tidak diubah.")

    def _seed_promo_and_reservations(self):
        today = date.today()
        Promotion.objects.get_or_create(
            code="WELCOME10",
            defaults={"name": "Welcome 10%", "discount_type": "percent", "discount_value": 10,
                      "max_discount": 200000, "start_date": today, "end_date": today + timedelta(days=90), "quota": 100},
        )
        customer = User.objects.get(email="customer@example.com")
        if Reservation.objects.filter(user=customer).exists():
            return
        std, dlx = RoomType.objects.get(name="AC Standar"), RoomType.objects.get(name="AC + TV + Air Panas")

        def make(key, room_type, start, nights, guests, **kw):
            return booking.create_reservation(
                user=customer, idempotency_key=key, check_in=today + timedelta(days=start),
                check_out=today + timedelta(days=start + nights), guest_count=guests,
                items=[{"room_type": room_type.pk, "quantity": 1}], **kw,
            )[0]

        make("seed-waiting-0001", std, 10, 2, 2)
        # Status confirmed di bawah hanya untuk data seed. Di sistem nyata, confirmed HANYA lewat webhook
        # pembayaran yang terverifikasi (Phase 4).
        transition(make("seed-confirmed-01", dlx, 20, 3, 2, promo_code="WELCOME10").pk, "confirmed")
        transition(make("seed-cancelled-01", std, 5, 1, 1).pk, "cancelled", reason="seed")
