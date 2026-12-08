from datetime import timedelta

from django.utils import timezone

from apps.operations.tests.base import OpsTestCase
from apps.payments.models import Payment
from apps.reservations.models import ReservationStatus as RS
from apps.reservations.services.cancellation import cancel_reservation
from apps.reservations.services.transitions import transition

from ..services import ReportRangeError, build_report, resolve_range


class RangeTests(OpsTestCase):
    def test_presets(self):
        today = timezone.localdate()
        self.assertEqual(resolve_range("today", None, None), (today, today))
        s, e = resolve_range("week", None, None)
        self.assertEqual((s.weekday(), e), (0, today))
        self.assertEqual(resolve_range("month", None, None)[0].day, 1)

    def test_custom_validation(self):
        today = timezone.localdate()
        with self.assertRaises(ReportRangeError):
            resolve_range("custom", None, None)
        with self.assertRaises(ReportRangeError):
            resolve_range("custom", today, today - timedelta(days=1))
        with self.assertRaises(ReportRangeError):
            resolve_range("custom", today - timedelta(days=400), today)
        with self.assertRaises(ReportRangeError):
            resolve_range("zzz", None, None)


class ReportNumbersTests(OpsTestCase):
    def setUp(self):
        super().setUp()
        self.today = timezone.localdate()

    def report(self):
        return build_report(self.today - timedelta(days=1), self.today + timedelta(days=10))

    def test_revenue_occupancy_and_popular_type(self):
        r1 = self.confirmed(start=2, nights=3)                      # Standard 1 kamar, 3 malam
        r2 = self.confirmed(start=2, nights=2, room_type=self.dlx)  # Deluxe 1 kamar, 2 malam
        rep = self.report()
        total = int(r1.total_price + r2.total_price)
        self.assertEqual(rep["totals"]["revenue_gross"], total)
        self.assertEqual(rep["totals"]["revenue_net"], total)
        self.assertEqual(rep["totals"]["room_nights_sold"], 5)
        self.assertEqual(rep["popular_room_types"][0], {"room_type": "Standard", "room_nights": 3})
        self.assertEqual(sum(x["gross"] for x in rep["revenue"]), total)
        rooms = rep["occupancy"]["total_rooms"]
        day2 = next(x for x in rep["occupancy"]["by_day"] if x["date"] == self.today + timedelta(days=2))
        self.assertEqual((day2["sold"], day2["rate"]), (2, round(2 / rooms * 100, 1)))
        self.assertEqual(rep["payments"]["by_status"]["paid"], 2)

    def test_unpaid_and_expired_do_not_count_as_sold_or_revenue(self):
        r = self.reservation(start=2)
        self.make_payment(r)
        transition(r.pk, RS.EXPIRED, reason="hold_expired")
        rep = self.report()
        self.assertEqual(rep["totals"]["revenue_gross"], 0)
        self.assertEqual(rep["totals"]["room_nights_sold"], 0)
        self.assertEqual(rep["cancellations"]["expired"], 1)

    def test_cancellation_with_refund_reduces_net(self):
        r = self.confirmed(start=40, nights=2)  # jauh -> refund penuh sesuai kebijakan default
        with self.captureOnCommitCallbacks(execute=True):
            cancel_reservation(r.pk, actor=self.user)
        rep = self.report()
        self.assertEqual(rep["cancellations"]["cancelled"], 1)
        self.assertEqual(rep["totals"]["revenue_gross"], int(r.total_price))
        self.assertEqual(rep["totals"]["revenue_net"], rep["totals"]["revenue_gross"] - rep["totals"]["refunded"])
        self.assertGreaterEqual(rep["totals"]["refunded"], 0)
        self.assertEqual(rep["totals"]["cancellation_rate"], 100.0)

    def test_stay_partially_outside_range_is_clipped(self):
        self.confirmed(start=8, nights=5)  # malam ke-8..12; rentang berakhir hari +10 -> 3 malam (8,9,10)
        self.assertEqual(self.report()["totals"]["room_nights_sold"], 3)

    def test_empty_range_is_zero_not_error(self):
        rep = build_report(self.today, self.today)
        self.assertEqual(rep["totals"]["revenue_net"], 0)
        self.assertEqual(rep["totals"]["occupancy_rate"], 0)
        self.assertEqual(len(rep["revenue"]), 1)


class ReportApiTests(OpsTestCase):
    def test_admin_only(self):
        for url in ("/api/admin/reports/", "/api/admin/dashboard/", "/api/admin/audit-logs/"):
            self.assertEqual(self.client.get(url).status_code, 401, url)
            self.as_staff(self.recep)
            self.assertEqual(self.client.get(url).status_code, 403, url)
            self.client.cookies.clear()
            self.login()
            self.assertEqual(self.client.get(url).status_code, 403, url)
            self.client.cookies.clear()

    def test_admin_gets_report_and_validation_errors(self):
        self.as_staff(self.admin)
        self.assertEqual(self.client.get("/api/admin/reports/?range=week").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/reports/?range=custom").status_code, 400)
        self.assertEqual(self.client.get("/api/admin/reports/?range=custom&start=2026-01-02&end=2026-01-01").status_code, 400)
        self.assertEqual(self.client.get("/api/admin/reports/?range=nope").status_code, 400)

    def test_dashboard_numbers(self):
        r = self.confirmed(start=0, nights=1)
        self.as_staff(self.admin)
        d = self.client.get("/api/admin/dashboard/").json()
        self.assertEqual(d["reservations_total"], 1)
        self.assertEqual(d["revenue_today"], int(r.total_price))
        self.assertEqual(d["payments_by_status"]["paid"], 1)
        self.assertEqual(d["rooms"]["total"], 3)

    def test_audit_log_list_and_filter(self):
        from apps.operations.services import audit
        audit.record(self.admin, "demo.one", "x", 1)
        audit.record(self.recep, "demo.two", "x", 2)
        self.as_staff(self.admin)
        data = self.client.get("/api/admin/audit-logs/?action=demo.two").json()
        self.assertEqual([x["action"] for x in data["results"]], ["demo.two"])
