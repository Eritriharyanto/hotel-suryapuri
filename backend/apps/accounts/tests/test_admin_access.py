from apps.accounts.models import Role, User

from .base import AuthTestCase, make_user


class AdminAccessTests(AuthTestCase):
    ENDPOINTS = ["/api/admin/users/", "/api/admin/rooms/", "/api/admin/room-types/", "/api/admin/facilities/"]

    def test_anonymous_gets_401(self):
        for url in self.ENDPOINTS:
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_customer_and_receptionist_get_403(self):
        for role in (Role.CUSTOMER, Role.RECEPTIONIST):
            self.client.cookies.clear()
            make_user(f"{role}@example.com", role=role)
            self.login(f"{role}@example.com")
            for url in self.ENDPOINTS:
                self.assertEqual(self.client.get(url).status_code, 403, (role, url))

    def test_admin_can_list(self):
        make_user("admin@example.com", role=Role.ADMIN)
        self.login("admin@example.com")
        for url in self.ENDPOINTS:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_admin_creates_receptionist_without_password(self):
        make_user("admin@example.com", role=Role.ADMIN)
        self.login("admin@example.com")
        resp = self.client.post("/api/admin/receptionists/", {"name": "Rina", "email": "rina@example.com"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        user = User.objects.get(email="rina@example.com")
        self.assertEqual(user.role, Role.RECEPTIONIST)
        self.assertFalse(user.has_usable_password())

    def test_admin_cannot_change_role_or_deactivate_self(self):
        admin = make_user("admin@example.com", role=Role.ADMIN)
        cust = make_user("c@example.com")
        self.login("admin@example.com")
        self.client.patch(f"/api/admin/users/{cust.pk}/", {"role": "admin"}, format="json")
        cust.refresh_from_db()
        self.assertEqual(cust.role, Role.CUSTOMER)
        self.assertEqual(self.client.patch(f"/api/admin/users/{admin.pk}/", {"is_active": False}, format="json").status_code, 400)

    def test_deactivating_user_blocks_their_access(self):
        make_user("admin@example.com", role=Role.ADMIN)
        cust = make_user("c@example.com")
        victim = self.client_class()
        self.login("c@example.com", client=victim)
        self.login("admin@example.com")
        self.client.patch(f"/api/admin/users/{cust.pk}/", {"is_active": False}, format="json")
        self.assertEqual(victim.get("/api/auth/me/").status_code, 401)

    def test_staff_reaches_django_admin_flag_only_for_admin_role(self):
        self.assertTrue(make_user("a@example.com", role=Role.ADMIN).is_staff)
        self.assertFalse(make_user("r@example.com", role=Role.RECEPTIONIST).is_staff)
