from django.core import mail

from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.notifications.models import Notification, NotificationType
from apps.notifications.services import notify, notify_admins
from apps.payments.tests.base import PayTestCase
from apps.reservations.services.cancellation import cancel_reservation


class NotificationTests(PayTestCase):
    def test_booking_and_payment_create_notifications_for_owner_only(self):
        other = make_user("other@example.com")
        r = self.reservation()
        self.pay(r)
        mine = Notification.objects.filter(user=self.user)
        self.assertGreaterEqual(mine.count(), 2)
        self.assertFalse(Notification.objects.filter(user=other).exists())

    def test_api_list_unread_read_and_isolation(self):
        other = make_user("other@example.com")
        notify(other, NotificationType.ADMIN_ALERT, "rahasia", "milik orang lain")
        self.pay(self.reservation())
        self.login()
        listing = self.client.get("/api/notifications/")
        self.assertEqual(listing.status_code, 200)
        rows = listing.json()["results"]
        self.assertTrue(rows)
        self.assertNotIn("rahasia", [x["title"] for x in rows])
        unread = self.client.get("/api/notifications/unread-count/").json()["count"]
        self.assertEqual(unread, len(rows))
        first = rows[0]["id"]
        self.assertEqual(self.client.post(f"/api/notifications/{first}/read/").status_code, 200)
        self.assertEqual(self.client.get("/api/notifications/unread-count/").json()["count"], unread - 1)
        foreign = Notification.objects.get(user=other).pk
        self.assertEqual(self.client.post(f"/api/notifications/{foreign}/read/").status_code, 404)
        self.assertEqual(self.client.post("/api/notifications/read-all/").json()["updated"], unread - 1)
        self.assertEqual(self.client.get("/api/notifications/unread-count/").json()["count"], 0)

    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/notifications/").status_code, 401)

    def test_notify_admins_only_reaches_active_admins(self):
        a = make_user("a@example.com", role=Role.ADMIN)
        make_user("off@example.com", role=Role.ADMIN, is_active=False)
        make_user("rec@example.com", role=Role.RECEPTIONIST)
        notify_admins(NotificationType.ADMIN_ALERT, "t", "b")
        self.assertEqual(list(Notification.objects.values_list("user_id", flat=True)), [a.pk])

    def test_email_channel_sends_mail(self):
        with self.captureOnCommitCallbacks(execute=True):
            notify(self.user, NotificationType.ADMIN_ALERT, "Judul", "Isi", channels=("inapp", "email"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

    def test_cancellation_notifies_customer(self):
        r = self.reservation()
        before = Notification.objects.filter(user=self.user).count()
        cancel_reservation(r.pk, actor=self.user)
        self.assertGreater(Notification.objects.filter(user=self.user).count(), before)
