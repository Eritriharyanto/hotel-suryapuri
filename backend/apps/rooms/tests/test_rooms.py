from apps.accounts.models import Role
from apps.accounts.tests.base import AuthTestCase, make_user
from apps.rooms.models import Facility, Room, RoomType


class PublicRoomTests(AuthTestCase):
    def setUp(self):
        self.wifi = Facility.objects.create(name="WiFi", icon="wifi")
        self.std = RoomType.objects.create(name="Standard", capacity=2, price_per_night="500000")
        self.suite = RoomType.objects.create(name="Suite", capacity=4, price_per_night="1500000")
        self.hidden = RoomType.objects.create(name="Old", capacity=2, price_per_night="1", status="inactive")
        self.std.facilities.add(self.wifi)

    def test_public_list_hides_inactive_and_supports_filters(self):
        data = self.client.get("/api/rooms/").json()
        self.assertEqual({r["name"] for r in data["results"]}, {"Standard", "Suite"})
        self.assertEqual(self.client.get("/api/rooms/?min_capacity=3").json()["count"], 1)
        self.assertEqual(self.client.get("/api/rooms/?max_price=600000").json()["count"], 1)
        self.assertEqual(self.client.get("/api/rooms/?facility=%d" % self.wifi.pk).json()["count"], 1)
        self.assertEqual(self.client.get("/api/rooms/?search=suite").json()["count"], 1)

    def test_detail_and_inactive_detail(self):
        detail = self.client.get(f"/api/rooms/{self.std.pk}/").json()
        self.assertEqual(detail["facilities"][0]["name"], "WiFi")
        self.assertEqual(self.client.get(f"/api/rooms/{self.hidden.pk}/").status_code, 404)

    def test_error_format(self):
        body = self.client.get("/api/rooms/99999/").json()
        self.assertEqual(set(body), {"code", "message", "details"})


class AdminRoomTests(AuthTestCase):
    """Kamar & tipe kamar bersifat TETAP: admin hanya mengubah detail tipe, tidak menambah/menghapus apa pun."""

    def setUp(self):
        make_user("admin@example.com", role=Role.ADMIN)
        self.login("admin@example.com")
        self.fac = Facility.objects.create(name="AC")
        self.rt = RoomType.objects.create(name="AC Standar", capacity=2, price_per_night="180000")
        self.room = Room.objects.create(room_number="1", room_type=self.rt)

    def test_admin_cannot_add_or_delete_room_types_or_rooms(self):
        self.assertEqual(self.client.post("/api/admin/room-types/", {"name": "Baru", "capacity": 2, "price_per_night": "1"}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/admin/room-types/{self.rt.pk}/").status_code, 405)
        self.assertEqual(self.client.post("/api/admin/rooms/", {"room_type": self.rt.pk, "room_number": "99"}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/admin/rooms/{self.room.pk}/").status_code, 405)
        self.assertEqual(self.client.patch(f"/api/admin/rooms/{self.room.pk}/", {"status": "unavailable", "room_number": "77"}, format="json").status_code, 405)
        self.assertEqual((RoomType.objects.count(), Room.objects.count()), (1, 1))
        self.room.refresh_from_db()
        self.assertEqual((self.room.room_number, self.room.status, self.room.is_active), ("1", "available", True))

    def test_admin_can_list_rooms_read_only(self):
        rows = self.client.get("/api/admin/rooms/").json()
        self.assertEqual(rows["count"], 1)
        self.assertEqual(rows["results"][0]["room_number"], "1")

    def test_admin_can_edit_room_type_details(self):
        r = self.client.patch(f"/api/admin/room-types/{self.rt.pk}/", {"price_per_night": "190000", "facility_ids": [self.fac.pk]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["facilities"][0]["name"], "AC")
        self.assertEqual(r.json()["room_numbers"], ["1"])
        self.rt.refresh_from_db()
        self.assertEqual(str(self.rt.price_per_night), "190000.00")

    def test_invalid_room_type_values(self):
        bad = self.client.patch(f"/api/admin/room-types/{self.rt.pk}/", {"capacity": 0, "price_per_night": "-1"}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_django_admin_site_also_blocks_add_and_delete(self):
        from django.contrib import admin
        from django.test import RequestFactory

        req = RequestFactory().get("/")
        for model in (Room, RoomType):
            ma = admin.site._registry[model]
            self.assertFalse(ma.has_add_permission(req))
            self.assertFalse(ma.has_delete_permission(req))
