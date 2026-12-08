from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.operations.models import CheckIn
from apps.reservations.models import ReservationStatus as RS
from apps.reservations.tests.base import day, verified_user
from apps.rooms.models import Room

from .base import OpsTestCase

BASE = "/api/receptionist"
ID = {"identity_type": "ktp", "identity_number": "3271012345678901", "notes": "ok"}


def rows(resp):
    data = resp.json()
    return data["results"] if isinstance(data, dict) and "results" in data else data


class StaffAccessTests(OpsTestCase):
    URLS = [f"{BASE}/dashboard/", f"{BASE}/reservations/", f"{BASE}/rooms/"]

    def test_anonymous_401_customer_403_staff_ok(self):
        for u in self.URLS:
            self.assertEqual(self.client.get(u).status_code, 401, u)
        self.login()  # customer
        for u in self.URLS:
            self.assertEqual(self.client.get(u).status_code, 403, u)
        for body_url in ("check-in/", "check-out/"):
            self.assertEqual(self.client.post(f"{BASE}/{body_url}", {}, format="json").status_code, 403)
        for staff in (self.recep, self.admin):
            self.as_staff(staff)
            for u in self.URLS:
                self.assertEqual(self.client.get(u).status_code, 200, (staff.role, u))

    def test_staff_cannot_use_customer_endpoints_or_admin_management(self):
        self.as_staff(self.recep)
        self.assertEqual(self.client.get("/api/admin/users/").status_code, 403)
        self.assertEqual(self.client.get("/api/reservations/").status_code, 403)


class CheckInOutApiTests(OpsTestCase):
    def setUp(self):
        super().setUp()
        self.r = self.confirmed()
        self.as_staff(self.recep)

    def test_full_flow_and_masked_identity(self):
        resp = self.client.post(f"{BASE}/check-in/", {"reservation_id": str(self.r.pk), **ID}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["identity_masked"], "********8901")
        self.assertNotIn("3271", resp.content.decode())
        detail = self.client.get(f"{BASE}/reservations/{self.r.pk}/").json()
        self.assertEqual(detail["status"], RS.CHECKED_IN)
        self.assertNotIn("3271012345678901", str(detail))
        self.assertEqual(detail["check_in_info"]["receptionist"], self.recep.name)
        self.assertEqual(detail["rooms"][0]["room_status"], "occupied")
        out = self.client.post(f"{BASE}/check-out/", {"reservation_id": str(self.r.pk)}, format="json")
        self.assertEqual(out.status_code, 201, out.content)
        detail = self.client.get(f"{BASE}/reservations/{self.r.pk}/").json()
        self.assertEqual((detail["status"], detail["rooms"][0]["room_status"]), (RS.CHECKED_OUT, "cleaning"))
        self.assertEqual([h["to_status"] for h in detail["history"]][-2:], ["checked_in", "checked_out"])

    def test_error_shapes(self):
        url = f"{BASE}/check-in/"
        bad = self.client.post(url, {"reservation_id": str(self.r.pk), "identity_type": "ktp", "identity_number": "1"}, format="json")
        self.assertEqual((bad.status_code, bad.json()["code"]), (400, "validation_error"))
        unpaid = self.reservation(start=0, room_type=self.dlx)
        resp = self.client.post(url, {"reservation_id": str(unpaid.pk), **ID}, format="json")
        self.assertEqual((resp.status_code, resp.json()["code"]), (409, "not_paid"))
        missing = self.client.post(url, {"reservation_id": "00000000-0000-0000-0000-000000000000", **ID}, format="json")
        self.assertEqual(missing.status_code, 404)
        self.client.post(url, {"reservation_id": str(self.r.pk), **ID}, format="json")
        again = self.client.post(url, {"reservation_id": str(self.r.pk), **ID}, format="json")
        self.assertEqual(again.json()["code"], "already_checked_in")
        self.assertEqual(CheckIn.objects.count(), 1)

    def test_detail_reports_blockers(self):
        Room.objects.filter(reservation_rooms__reservation=self.r).update(status="cleaning")
        detail = self.client.get(f"{BASE}/reservations/{self.r.pk}/").json()
        self.assertEqual([b["code"] for b in detail["check_in_blockers"]], ["room_not_ready"])

    def test_early_check_in_403_for_receptionist_ok_for_admin(self):
        early = self.confirmed(start=4, room_type=self.dlx)
        payload = {"reservation_id": str(early.pk), **ID}
        resp = self.client.post(f"{BASE}/check-in/", payload, format="json")
        self.assertEqual((resp.status_code, resp.json()["code"]), (403, "early_checkin_requires_admin"))
        self.as_staff(self.admin)
        ok = self.client.post(f"{BASE}/check-in/", {**payload, "override_reason": "Kamar kosong, tamu tiba pagi"}, format="json")
        self.assertEqual(ok.status_code, 201, ok.content)


class ListingAndDashboardTests(OpsTestCase):
    def setUp(self):
        super().setUp()
        self.today = self.confirmed(start=0, nights=2)
        self.tomorrow = self.confirmed(start=1, nights=2, room_type=self.dlx)
        self.waiting = self.reservation(start=5)
        self.inhouse = self.confirmed(start=0, nights=1)
        from apps.operations.services import stays
        stays.check_in(self.inhouse.pk, actor=self.recep, identity_type="ktp", identity_number="1234567890")
        self.as_staff(self.recep)

    def test_dashboard_counts(self):
        d = self.client.get(f"{BASE}/dashboard/").json()
        self.assertEqual(d["arrivals_today"], 1)
        self.assertEqual(d["arrivals_tomorrow"], 1)
        self.assertEqual(d["departures_today"], 0)
        self.assertEqual((d["in_house_reservations"], d["in_house_guests"]), (1, 1))
        self.assertEqual(d["rooms"]["total"], 3)
        self.assertEqual(d["rooms"]["occupied"], 1)
        self.assertEqual(d["arrivals_checked_in_today"], 1)

    def test_search_filters_and_scopes(self):
        get = lambda q: {x["reservation_code"] for x in rows(self.client.get(f"{BASE}/reservations/?{q}"))}
        self.assertEqual(get(f"search={self.today.reservation_code[-6:]}"), {self.today.reservation_code})
        self.assertEqual(get("search=Cust"), {r.reservation_code for r in (self.today, self.tomorrow, self.waiting, self.inhouse)})
        self.assertEqual(get("scope=arrivals_today"), {self.today.reservation_code})
        self.assertEqual(get("scope=in_house"), {self.inhouse.reservation_code})
        self.assertEqual(get("status=waiting_payment"), {self.waiting.reservation_code})
        self.assertEqual(get(f"check_in_from={day(1)}&check_in_to={day(1)}"), {self.tomorrow.reservation_code})

    def test_lookup_by_code_case_insensitive_and_404(self):
        code = self.today.reservation_code.lower()
        ok = self.client.get(f"{BASE}/reservations/lookup/?code={code}")
        self.assertEqual((ok.status_code, ok.json()["id"]), (200, str(self.today.pk)))
        self.assertEqual(self.client.get(f"{BASE}/reservations/lookup/?code=HTL-NOPE0000").status_code, 404)
        self.assertEqual(self.client.get(f"{BASE}/reservations/lookup/").status_code, 404)

    def test_rooms_list_shows_current_and_next(self):
        data = rows(self.client.get(f"{BASE}/rooms/"))
        occupied = [x for x in data if x["status"] == "occupied"]
        self.assertEqual(len(occupied), 1)
        self.assertEqual(occupied[0]["current_stay"]["reservation_code"], self.inhouse.reservation_code)
        with_next = [x for x in data if x["next_arrival"]]
        self.assertTrue(with_next)


class RoomStatusApiTests(OpsTestCase):
    def setUp(self):
        super().setUp()
        self.room = Room.objects.filter(room_type=self.std).first()

    def patch(self, status, room=None):
        return self.client.patch(f"{BASE}/rooms/{(room or self.room).pk}/status/", {"status": status}, format="json")

    def test_receptionist_and_admin_can_toggle_available_unavailable(self):
        for user in (self.recep, self.admin):
            self.as_staff(user)
            self.assertEqual(self.patch("unavailable").json()["status"], "unavailable")
            self.assertEqual(self.patch("available").json()["status"], "available")
        self.assertEqual(self.audit("room_status").count(), 4)

    def test_only_available_and_unavailable_are_settable(self):
        self.as_staff(self.recep)
        for bad in ("cleaning", "occupied", "maintenance", "bogus"):
            self.assertEqual(self.patch(bad).status_code, 400, bad)
        self.assertEqual(self.client.patch(f"{BASE}/rooms/9999/status/", {"status": "available"}, format="json").status_code, 404)

    def test_cleaning_room_can_be_released_or_marked_unavailable(self):
        self.as_staff(self.recep)
        Room.objects.filter(pk=self.room.pk).update(status="cleaning")
        self.assertEqual(self.patch("available").status_code, 200)
        Room.objects.filter(pk=self.room.pk).update(status="cleaning")
        self.assertEqual(self.patch("unavailable").status_code, 200)

    def test_customer_cannot_change_room_status(self):
        self.client.cookies.clear()
        self.login(self.user.email)
        self.assertEqual(self.patch("unavailable").status_code, 403)

    def test_unavailable_room_leaves_availability_and_returns(self):
        from apps.reservations.services.availability import available_rooms

        self.as_staff(self.recep)
        self.patch("unavailable")
        self.assertNotIn(self.room.pk, available_rooms(day(30), day(31)).values_list("pk", flat=True))
        self.patch("available")
        self.assertIn(self.room.pk, available_rooms(day(30), day(31)).values_list("pk", flat=True))

    def test_board_shows_status_per_date(self):
        r = self.confirmed(start=30, nights=2)
        booked = Room.objects.get(reservation_rooms__reservation=r)
        manual = Room.objects.filter(room_type=self.std).exclude(pk=booked.pk).first()
        Room.objects.filter(pk=manual.pk).update(status="unavailable")
        self.as_staff(self.recep)
        rows = {x["room_number"]: x for x in self.client.get(f"{BASE}/rooms/?date={day(30)}").json()}
        self.assertEqual((rows[booked.room_number]["date_status"], rows[booked.room_number]["date_reason"]), ("unavailable", "booked"))
        self.assertEqual((rows[manual.room_number]["date_status"], rows[manual.room_number]["date_reason"]), ("unavailable", "manual"))
        free = rows[Room.objects.get(room_type=self.dlx).room_number]
        self.assertEqual((free["date_status"], free["date_reason"]), ("available", None))
        # malam check-out bukan malam yang dihuni
        after = {x["room_number"]: x for x in self.client.get(f"{BASE}/rooms/?date={day(32)}").json()}
        self.assertEqual(after[booked.room_number]["date_status"], "available")
        self.assertEqual(self.client.get(f"{BASE}/rooms/?date=bukan-tanggal").status_code, 400)
        self.assertNotIn("date_status", self.client.get(f"{BASE}/rooms/").json()[0])

    def test_occupied_room_cannot_be_changed(self):
        r = self.confirmed()
        from apps.operations.services import stays
        stays.check_in(r.pk, actor=self.recep, identity_type="ktp", identity_number="1234567890")
        room = Room.objects.get(reservation_rooms__reservation=r)
        self.as_staff(self.admin)
        self.assertEqual(self.patch("available", room).json()["code"], "room_occupied")


class NoShowAndReassignApiTests(OpsTestCase):
    def test_reassign_and_no_show_endpoints(self):
        r = self.confirmed(start=6, nights=2)
        src = Room.objects.get(reservation_rooms__reservation=r)
        dst = Room.objects.exclude(pk=src.pk).get(room_type=self.std)
        self.as_staff(self.recep)
        ok = self.client.post(f"{BASE}/reservations/{r.pk}/reassign-room/", {"from_room": src.pk, "to_room": dst.pk, "reason": "AC rusak"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(ok.json()["rooms"][0]["room_number"], dst.room_number)
        early = self.client.post(f"{BASE}/reservations/{r.pk}/no-show/")
        self.assertEqual((early.status_code, early.json()["code"]), (409, "too_early"))
