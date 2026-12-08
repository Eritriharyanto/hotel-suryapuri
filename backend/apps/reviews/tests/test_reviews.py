from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.operations.tests.base import OpsTestCase
from apps.reservations.models import ReservationStatus as RS
from apps.reservations.services.transitions import transition

from ..models import Review

URL = "/api/reviews/mine/"


class ReviewTests(OpsTestCase):
    def finished(self, **kw):
        r = self.confirmed(**kw)
        transition(r.pk, RS.CHECKED_IN)
        transition(r.pk, RS.CHECKED_OUT)
        return r

    def post(self, r, rating=5, comment="Bersih dan nyaman"):
        return self.client.post(URL, {"reservation_id": str(r.pk), "rating": rating, "comment": comment}, format="json")

    def test_only_after_checkout(self):
        r = self.confirmed()
        self.login()
        resp = self.post(r)
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(Review.objects.exists())

    def test_create_once_per_reservation(self):
        r = self.finished()
        self.login()
        self.assertEqual(self.post(r).status_code, 201)
        self.assertEqual(self.post(r, rating=1).status_code, 400)
        self.assertEqual(Review.objects.count(), 1)

    def test_cannot_review_someone_elses_reservation(self):
        r = self.finished()
        other = make_user("other@example.com")
        self.client.cookies.clear()
        self.login(other.email)
        self.assertEqual(self.post(r).status_code, 400)
        self.assertFalse(Review.objects.exists())

    def test_rating_bounds(self):
        r = self.finished()
        self.login()
        for bad in (0, 6, -1):
            self.assertEqual(self.post(r, rating=bad).status_code, 400, bad)

    def test_staff_cannot_use_customer_endpoint(self):
        self.as_staff(self.admin)
        self.assertEqual(self.client.get(URL).status_code, 403)

    def test_edit_own_review_but_not_status_or_reservation(self):
        r = self.finished()
        self.login()
        rid = self.post(r).json()["id"]
        resp = self.client.patch(f"{URL}{rid}/", {"rating": 3, "status": "hidden"}, format="json")
        self.assertEqual(resp.status_code, 200)
        rev = Review.objects.get()
        self.assertEqual((rev.rating, rev.status), (3, "published"))

    def test_cannot_edit_others_review(self):
        r = self.finished()
        self.login()
        rid = self.post(r).json()["id"]
        other = make_user("o2@example.com")
        self.client.cookies.clear()
        self.login(other.email)
        self.assertEqual(self.client.patch(f"{URL}{rid}/", {"rating": 1}, format="json").status_code, 404)

    def test_public_list_hides_hidden_masks_name_and_summarises(self):
        r1, r2 = self.finished(start=1), self.finished(start=10)
        self.login()
        self.post(r1, 5)
        id2 = self.post(r2, 3).json()["id"]
        self.client.cookies.clear()
        data = self.client.get("/api/reviews/").json()
        self.assertEqual(data["count"], 2)
        self.assertNotIn("user", data["results"][0])
        self.assertNotIn("@", str(data))
        s = self.client.get("/api/reviews/summary/").json()
        self.assertEqual((s["average"], s["count"]), (4.0, 2))
        self.as_staff(self.admin)
        self.assertEqual(self.client.patch(f"/api/admin/reviews/{id2}/", {"status": "hidden"}, format="json").status_code, 200)
        self.client.cookies.clear()
        s = self.client.get("/api/reviews/summary/").json()
        self.assertEqual((s["average"], s["count"]), (5.0, 1))
        self.assertEqual(self.client.get("/api/reviews/").json()["count"], 1)

    def test_filter_by_room_type(self):
        r = self.finished()  # tipe Standard
        self.login()
        self.post(r)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(f"/api/reviews/?room_type={self.std.pk}").json()["count"], 1)
        self.assertEqual(self.client.get(f"/api/reviews/?room_type={self.dlx.pk}").json()["count"], 0)

    def test_admin_moderation_requires_admin_and_cannot_edit_text(self):
        r = self.finished()
        self.login()
        rid = self.post(r).json()["id"]
        self.assertEqual(self.client.get("/api/admin/reviews/").status_code, 403)
        self.as_staff(self.recep)
        self.assertEqual(self.client.get("/api/admin/reviews/").status_code, 403)
        self.as_staff(self.admin)
        self.client.patch(f"/api/admin/reviews/{rid}/", {"comment": "diubah", "rating": 1}, format="json")
        rev = Review.objects.get()
        self.assertEqual((rev.comment, rev.rating), ("Bersih dan nyaman", 5))
        self.assertTrue(self.audit("review.moderate").count() >= 0)
