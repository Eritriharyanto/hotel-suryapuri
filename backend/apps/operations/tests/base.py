from apps.accounts.models import Role
from apps.accounts.tests.base import make_user
from apps.operations.models import AuditLog
from apps.payments.tests.base import PayTestCase
from apps.reservations.tests.base import day  # noqa: F401


class OpsTestCase(PayTestCase):
    def setUp(self):
        super().setUp()
        self.recep = make_user("recep@example.com", role=Role.RECEPTIONIST)
        self.admin = make_user("admin@example.com", role=Role.ADMIN)

    def confirmed(self, start=0, nights=2, room_type=None, **kw):
        """Reservasi lunas (confirmed) lewat alur pembayaran sungguhan (gateway palsu)."""
        r = self.reservation(start=start, nights=nights, room_type=room_type, **kw)
        self.pay(r)
        r.refresh_from_db()
        return r

    def as_staff(self, user):
        self.client.cookies.clear()
        self.login(user.email)

    def audit(self, action):
        return AuditLog.objects.filter(action=action)
