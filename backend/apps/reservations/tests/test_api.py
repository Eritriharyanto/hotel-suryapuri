from decimal import Decimal as D

from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.reservations.models import Reservation

from .base import PW, ResvTestCase, book, day, verified_user
from .test_booking import promo

KEY = {"HTTP_IDEMPOTENCY_KEY": "api-key-00000001"}


def body(room_type, **kw):
    data = {"check_in_date": str(day(10)), "check_out_date": str(day(12)), "guest_count": 2,
            "items": [{"room_type": room_type.pk, "quantity": 1}]}
    data.update(kw)
    return data


class ReservationApiTests(ResvTestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def test_quote_is_computed_by_backend(self):
        r = self.client.post("/api/reservations/quote/", body(self.std, total=1, total_price=1, price=1), format="json")
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()
        self.assertEqual((d["nights"], d["subtotal"], d["total"]), (2, "1000000.00", "1200000.00"))
        self.assertEqual(d["lines"][0]["room_type_name"], "Standard")
        self.assertFalse(Reservation.objects.exists())  # quote tidak menahan kamar

    def test_quote_with_promo_and_unavailable(self):
        promo()
        d = self.client.post("/api/reservations/quote/", body(self.std, promo_code="hemat10"), format="json").json()
        self.assertEqual(d["discount"], "100000.00")
        book(self.user, self.dlx, day(10), day(12))
        r = self.client.post("/api/reservations/quote/", body(self.dlx), format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (409, "rooms_unavailable"))

    def test_create_requires_idempotency_key(self):
        r = self.client.post("/api/reservations/", body(self.std), format="json")
        self.assertEqual(r.status_code, 400)

    def test_create_ignores_client_prices_and_replay_returns_same(self):
        r = self.client.post("/api/reservations/", body(self.std, total_price="1", subtotal="1", status="confirmed", user=999),
                             format="json", **KEY)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual((d["status"], d["total_price"]), ("waiting_payment", "1200000.00"))
        self.assertEqual(d["rooms"][0]["room_number"], "101")
        again = self.client.post("/api/reservations/", body(self.std), format="json", **KEY)
        self.assertEqual((again.status_code, again["Idempotent-Replayed"], again.json()["id"]), (200, "true", d["id"]))
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertEqual(Reservation.objects.get().user, self.user)

    def test_list_and_detail_only_own(self):
        mine = book(self.user, self.std, day(10), day(12))
        other = verified_user("other@example.com")
        theirs = book(other, self.std, day(10), day(12))
        ids = [x["id"] for x in self.client.get("/api/reservations/").json()["results"]]
        self.assertEqual(ids, [str(mine.pk)])
        self.assertEqual(self.client.get(f"/api/reservations/{mine.pk}/").status_code, 200)
        # Customer A mengakses reservasi Customer B -> 404 (keberadaan data tidak bocor)
        self.assertEqual(self.client.get(f"/api/reservations/{theirs.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/reservations/{theirs.pk}/cancel/", format="json").status_code, 404)
        self.assertEqual(self.client.get(f"/api/reservations/{theirs.pk}/cancellation-preview/").status_code, 404)
        theirs.refresh_from_db()
        self.assertEqual(theirs.status, "waiting_payment")

    def test_cancel_flow(self):
        r = book(self.user, self.std, day(30), day(32))
        pv = self.client.get(f"/api/reservations/{r.pk}/cancellation-preview/").json()
        self.assertTrue(pv["allowed"])
        out = self.client.post(f"/api/reservations/{r.pk}/cancel/", {"reason": "batal"}, format="json")
        self.assertEqual(out.status_code, 200, out.content)
        self.assertEqual(out.json()["reservation"]["status"], "cancelled")
        again = self.client.post(f"/api/reservations/{r.pk}/cancel/", format="json")
        self.assertEqual((again.status_code, again.json()["code"]), (409, "cancellation_not_allowed"))

    def test_validation_errors_use_standard_format(self):
        r = self.client.post("/api/reservations/quote/", body(self.std, check_out_date=str(day(5))), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "validation_error")
        self.assertIn("check_out_date", r.json()["details"])

    def test_only_customers_and_authenticated(self):
        self.assertEqual(APIClient().get("/api/reservations/").status_code, 401)
        for role in (Role.RECEPTIONIST, Role.ADMIN):
            User.objects.create_user(email=f"{role}@example.com", password=PW, name=role, role=role)
            c = APIClient()
            c.post("/api/auth/login/", {"email": f"{role}@example.com", "password": PW}, format="json")
            self.assertEqual(c.get("/api/reservations/").status_code, 403)
            self.assertEqual(c.post("/api/reservations/quote/", body(self.std), format="json").status_code, 403)

    def test_unverified_customer_gets_403_on_create(self):
        User.objects.create_user(email="u@example.com", password=PW, name="U")
        c = APIClient()
        c.post("/api/auth/login/", {"email": "u@example.com", "password": PW}, format="json")
        r = c.post("/api/reservations/", body(self.std), format="json", **KEY)
        self.assertEqual((r.status_code, r.json()["code"]), (403, "email_not_verified"))

    def test_create_requires_csrf_with_cookie_auth(self):
        c = APIClient(enforce_csrf_checks=True)
        token = c.get("/api/auth/csrf/").json()["csrfToken"]
        c.post("/api/auth/login/", {"email": "cust@example.com", "password": PW}, format="json")
        self.assertEqual(c.post("/api/reservations/", body(self.std), format="json", **KEY).status_code, 403)
        ok = c.post("/api/reservations/", body(self.std), format="json", HTTP_X_CSRFTOKEN=token, **KEY)
        self.assertEqual(ok.status_code, 201, ok.content)


class AdminConfigApiTests(ResvTestCase):
    def setUp(self):
        super().setUp()
        User.objects.create_user(email="adm@example.com", password=PW, name="A", role=Role.ADMIN)
        self.login("adm@example.com")

    def test_customer_cannot_use_admin_config(self):
        c = APIClient()
        c.post("/api/auth/login/", {"email": "cust@example.com", "password": PW}, format="json")
        for url in ("/api/admin/settings/", "/api/admin/promotions/", "/api/admin/room-blocks/", "/api/admin/cancellation-policies/"):
            self.assertEqual(c.get(url).status_code, 403, url)

    def test_settings_change_applies_to_new_reservations_only(self):
        old = book(self.user, self.std, day(10), day(12))
        r = self.client.patch("/api/admin/settings/", {"tax_rate": "11.00", "service_rate": "5.00"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        new = book(self.user, self.std, day(20), day(22))
        old.refresh_from_db()
        self.assertEqual(old.tax, D("100000"))                     # snapshot lama tetap
        self.assertEqual((new.tax, new.service_charge), (D("110000"), D("50000")))
        bad = self.client.patch("/api/admin/settings/", {"tax_rate": "150"}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_promotion_crud_validation(self):
        data = {"code": "ramadan", "name": "R", "discount_type": "percent", "discount_value": "20",
                "start_date": str(day(0)), "end_date": str(day(10))}
        r = self.client.post("/api/admin/promotions/", data, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (201, "RAMADAN"))
        self.assertEqual(self.client.post("/api/admin/promotions/", data, format="json").status_code, 400)  # duplikat
        bad = self.client.post("/api/admin/promotions/", {**data, "code": "X", "discount_value": "150"}, format="json")
        self.assertEqual(bad.status_code, 400)
        bad = self.client.post("/api/admin/promotions/", {**data, "code": "Y", "end_date": str(day(-3))}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_room_block_rules(self):
        room = self.rooms["dlx"][0]
        ok = self.client.post("/api/admin/room-blocks/", {"room": room.pk, "start_date": str(day(5)), "end_date": str(day(8)), "reason": "AC rusak"}, format="json")
        self.assertEqual(ok.status_code, 201, ok.content)
        overlap = self.client.post("/api/admin/room-blocks/", {"room": room.pk, "start_date": str(day(7)), "end_date": str(day(9)), "reason": "x"}, format="json")
        self.assertEqual(overlap.status_code, 400)
        book(self.user, self.dlx, day(20), day(22))
        clash = self.client.post("/api/admin/room-blocks/", {"room": room.pk, "start_date": str(day(21)), "end_date": str(day(23)), "reason": "x"}, format="json")
        self.assertEqual(clash.status_code, 400)  # tidak boleh memblokir kamar yang sudah dipesan
        reverse = self.client.post("/api/admin/room-blocks/", {"room": room.pk, "start_date": str(day(9)), "end_date": str(day(9)), "reason": "x"}, format="json")
        self.assertEqual(reverse.status_code, 400)

    def test_cancellation_policy_edit_only_affects_new_reservations(self):
        old = book(self.user, self.std, day(30), day(32))
        pol = self.client.get("/api/admin/cancellation-policies/")
        self.assertEqual(pol.status_code, 200)
        r = self.client.post("/api/admin/cancellation-policies/", {
            "name": "Ketat", "is_default": True, "min_hours_to_cancel": 48,
            "rules": [{"min_hours_before_checkin": 240, "refund_percent": "100"}, {"min_hours_before_checkin": 0, "refund_percent": "0"}],
        }, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(sum(1 for p in self.client.get("/api/admin/cancellation-policies/").json()["results"] if p["is_default"]), 1)
        new = book(self.user, self.std, day(40), day(42))
        self.assertEqual(new.policy_snapshot["min_hours_to_cancel"], 48)
        old.refresh_from_db()
        self.assertEqual(old.policy_snapshot["min_hours_to_cancel"], 0)
        dup = self.client.post("/api/admin/cancellation-policies/", {"name": "X", "rules": [
            {"min_hours_before_checkin": 1, "refund_percent": "10"}, {"min_hours_before_checkin": 1, "refund_percent": "20"}]}, format="json")
        self.assertEqual(dup.status_code, 400)
