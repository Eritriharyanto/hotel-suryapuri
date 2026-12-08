from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.operations import crypto
from apps.operations.errors import OperationError
from apps.operations.models import CheckIn, CheckOut
from apps.operations.services import stays
from apps.payments.models import Payment, PaymentStatus as PS
from apps.reservations.models import Reservation, ReservationRoom, ReservationStatus as RS
from apps.reservations.services.cancellation import cancel_reservation
from apps.reservations.tests.base import book, day, verified_user
from apps.rooms.models import Room, RoomBlock

from .base import OpsTestCase

ID = dict(identity_type="ktp", identity_number="3271 0123-4567.8901")


class CheckInTests(OpsTestCase):
    def ci(self, r, actor=None, **kw):
        return stays.check_in(r.pk, actor=actor or self.recep, **{**ID, **kw})

    def test_valid_check_in(self):
        r = self.confirmed()
        rec = self.ci(r, notes="Datang naik taksi")
        r.refresh_from_db()
        self.assertEqual(r.status, RS.CHECKED_IN)
        self.assertEqual(rec.receptionist, self.recep)
        self.assertEqual(rec.identity_last4, "8901")
        self.assertEqual(list(Room.objects.filter(reservation_rooms__reservation=r).values_list("status", flat=True)), ["occupied"])
        self.assertEqual(self.audit("check_in").count(), 1)

    def test_identity_is_encrypted_at_rest_and_never_in_audit(self):
        r = self.confirmed()
        rec = self.ci(r)
        raw = CheckIn.objects.values_list("identity_number_encrypted", flat=True).get(pk=rec.pk)
        self.assertNotIn("3271", raw)
        self.assertEqual(crypto.decrypt(raw), "3271012345678901")
        self.assertNotIn("3271", str(self.audit("check_in").get().metadata))

    def test_identity_validation(self):
        r = self.confirmed()
        for bad in ("12", "", "abc def$%", "x" * 40):
            with self.assertRaises(ValidationError, msg=bad):
                self.ci(r, identity_number=bad)
        with self.assertRaises(ValidationError):
            self.ci(r, identity_type="npwp")
        r.refresh_from_db()
        self.assertEqual(r.status, RS.CONFIRMED)

    def test_unpaid_reservation_rejected(self):
        r = self.reservation(start=0)
        with self.assertRaises(OperationError) as c:
            self.ci(r)
        self.assertEqual(c.exception.detail.code, "not_paid")

    def test_confirmed_without_verified_payment_rejected(self):
        r = self.confirmed()
        Payment.objects.filter(reservation=r).update(status=PS.REFUNDED)  # mis. refund manual admin
        with self.assertRaises(OperationError) as c:
            self.ci(r)
        self.assertEqual(c.exception.detail.code, "not_paid")

    def test_twice_rejected(self):
        r = self.confirmed()
        self.ci(r)
        with self.assertRaises(OperationError) as c:
            self.ci(r)
        self.assertEqual(c.exception.detail.code, "already_checked_in")
        self.assertEqual(CheckIn.objects.count(), 1)

    def test_cancelled_or_expired_rejected(self):
        r = self.confirmed(start=10)
        with self.captureOnCommitCallbacks(execute=True):
            cancel_reservation(r.pk, actor=self.user)
        with self.assertRaises(OperationError) as c:
            self.ci(r)
        self.assertEqual(c.exception.detail.code, "invalid_status")

    def test_early_check_in_needs_admin_with_reason(self):
        r = self.confirmed(start=3)
        with self.assertRaises(OperationError) as c:
            self.ci(r)
        self.assertEqual((c.exception.detail.code, c.exception.status_code), ("early_checkin_requires_admin", 403))
        with self.assertRaises(ValidationError):
            self.ci(r, actor=self.admin)  # tanpa alasan
        rec = self.ci(r, actor=self.admin, override_reason="Tamu tiba lebih awal, kamar kosong")
        self.assertEqual(rec.early_override_reason, "Tamu tiba lebih awal, kamar kosong")
        self.assertTrue(self.audit("check_in").get().metadata["early_override"])

    def test_late_arrival_within_stay_is_allowed_but_after_stay_is_not(self):
        r = self.confirmed(start=0, nights=3)
        day2 = timezone.now() + timedelta(days=1)
        self.assertEqual(self.ci(r, now=day2).reservation_id, r.pk)
        r2 = self.confirmed(start=0, nights=2, room_type=self.dlx)
        with self.assertRaises(OperationError) as c:
            self.ci(r2, now=timezone.now() + timedelta(days=2))
        self.assertEqual(c.exception.detail.code, "stay_ended")

    def test_room_not_ready_blocks_and_nothing_changes(self):
        r = self.confirmed()
        room = Room.objects.get(reservation_rooms__reservation=r)
        for st in ("cleaning", "maintenance", "occupied"):
            Room.objects.filter(pk=room.pk).update(status=st)
            with self.assertRaises(OperationError) as c:
                self.ci(r)
            self.assertEqual(c.exception.detail.code, "room_not_ready", st)
        r.refresh_from_db()
        self.assertEqual(r.status, RS.CONFIRMED)
        self.assertFalse(CheckIn.objects.exists())

    def test_unknown_reservation_is_404(self):
        with self.assertRaises(OperationError) as c:
            stays.check_in("00000000-0000-0000-0000-000000000000", actor=self.recep, **ID)
        self.assertEqual(c.exception.status_code, 404)


class CheckOutTests(OpsTestCase):
    def test_check_out_releases_room_and_marks_cleaning(self):
        r = self.confirmed(nights=2)
        stays.check_in(r.pk, actor=self.recep, **ID)
        rec = stays.check_out(r.pk, actor=self.recep, notes="Semua baik")
        r.refresh_from_db()
        self.assertEqual(r.status, RS.CHECKED_OUT)
        self.assertEqual(rec.notes, "Semua baik")
        room = Room.objects.get(reservation_rooms__reservation=r)
        self.assertEqual(room.status, "cleaning")
        self.assertFalse(ReservationRoom.objects.get(reservation=r).is_active)
        self.assertEqual(self.audit("check_out").count(), 1)

    def test_early_check_out_frees_remaining_nights_for_new_booking(self):
        r = self.confirmed(start=0, nights=4, room_type=self.dlx)  # Deluxe hanya 1 kamar
        stays.check_in(r.pk, actor=self.recep, **ID)
        with self.assertRaises(Exception):
            book(verified_user("o@example.com"), self.dlx, day(2), day(3))  # masih terisi
        stays.check_out(r.pk, actor=self.recep)
        other = book(verified_user("o2@example.com"), self.dlx, day(2), day(3))
        self.assertEqual(other.status, RS.WAITING_PAYMENT)

    def test_invalid_states(self):
        r = self.confirmed()
        with self.assertRaises(OperationError) as c:
            stays.check_out(r.pk, actor=self.recep)  # belum check-in
        self.assertEqual(c.exception.detail.code, "invalid_status")
        stays.check_in(r.pk, actor=self.recep, **ID)
        stays.check_out(r.pk, actor=self.recep)
        with self.assertRaises(OperationError) as c:
            stays.check_out(r.pk, actor=self.recep)
        self.assertEqual(c.exception.detail.code, "already_checked_out")
        self.assertEqual(CheckOut.objects.count(), 1)


class NoShowTests(OpsTestCase):
    def test_only_after_check_in_date_passed(self):
        r = self.confirmed(start=0, nights=3)
        with self.assertRaises(OperationError) as c:
            stays.mark_no_show(r.pk, actor=self.recep)  # hari ini masih tanggal check-in
        self.assertEqual(c.exception.detail.code, "too_early")
        stays.mark_no_show(r.pk, actor=self.recep, now=timezone.now() + timedelta(days=1))
        r.refresh_from_db()
        self.assertEqual(r.status, RS.NO_SHOW)
        self.assertFalse(ReservationRoom.objects.get(reservation=r).is_active)  # kamar dilepas
        self.assertEqual(Payment.objects.get(reservation=r).status, PS.PAID)  # tidak ada refund otomatis
        self.assertEqual(self.audit("no_show").count(), 1)

    def test_only_confirmed(self):
        r = self.reservation(start=0)
        with self.assertRaises(OperationError):
            stays.mark_no_show(r.pk, actor=self.recep, now=timezone.now() + timedelta(days=2))


class ReassignTests(OpsTestCase):
    def setUp(self):
        super().setUp()
        self.r = self.confirmed(start=5, nights=2)
        self.src = Room.objects.get(reservation_rooms__reservation=self.r)
        self.dst = Room.objects.exclude(pk=self.src.pk).get(room_type=self.std)

    def move(self, to=None, **kw):
        return stays.reassign_room(self.r.pk, actor=self.recep, from_room_id=self.src.pk, to_room_id=(to or self.dst).pk, **kw)

    def test_moves_to_free_room_of_same_type(self):
        self.move(reason="AC rusak")
        self.assertEqual(ReservationRoom.objects.get(reservation=self.r).room, self.dst)
        self.assertEqual(self.audit("reassign_room").get().metadata["to_room"], self.dst.room_number)

    def test_rejects_other_type_blocked_unavailable_and_occupied_by_other_booking(self):
        dlx_room = Room.objects.get(room_type=self.dlx)
        with self.assertRaises(OperationError) as c:
            self.move(to=dlx_room)
        self.assertEqual(c.exception.detail.code, "room_type_mismatch")
        Room.objects.filter(pk=self.dst.pk).update(status="unavailable")
        with self.assertRaises(OperationError) as c:
            self.move()
        self.assertEqual(c.exception.detail.code, "room_not_ready")
        Room.objects.filter(pk=self.dst.pk).update(status="available")
        RoomBlock.objects.create(room=self.dst, block_range=(day(5), day(6)), reason="Renovasi")
        with self.assertRaises(OperationError) as c:
            self.move()
        self.assertEqual(c.exception.detail.code, "room_blocked")
        RoomBlock.objects.all().delete()
        book(verified_user("o@example.com"), self.std, day(5), day(7))  # mengambil kamar tujuan
        with self.assertRaises(OperationError) as c:
            self.move()
        self.assertEqual(c.exception.detail.code, "room_unavailable")
        self.assertEqual(ReservationRoom.objects.get(reservation=self.r).room, self.src)  # tidak berubah

    def test_moving_in_house_guest_swaps_room_statuses(self):
        r = self.confirmed(start=0, nights=3, room_type=self.std)
        src = Room.objects.get(reservation_rooms__reservation=r)
        stays.check_in(r.pk, actor=self.recep, **ID)
        dst = Room.objects.filter(room_type=self.std).exclude(pk=src.pk).exclude(reservation_rooms__reservation=self.r).first()
        Room.objects.filter(pk=dst.pk).update(status="available")
        stays.reassign_room(r.pk, actor=self.recep, from_room_id=src.pk, to_room_id=dst.pk)
        src.refresh_from_db(); dst.refresh_from_db()
        self.assertEqual((src.status, dst.status), ("cleaning", "occupied"))
