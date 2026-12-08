from unittest import mock

from rest_framework.test import APIClient

from apps.accounts.models import Role, SocialAccount, User

from .base import STRONG, AuthTestCase, make_user

URL = "/api/auth/google/"
BODY = {"code": "abc", "code_verifier": "v" * 50}
PATCH = "apps.accounts.views.google_service.exchange_code_for_claims"


def claims(sub="g-1", email="new@example.com", verified=True, name="Google User"):
    return {"sub": sub, "email": email, "email_verified": verified, "name": name}


class GoogleLoginTests(AuthTestCase):
    def post(self, c):
        with mock.patch(PATCH, return_value=c):
            return self.client.post(URL, BODY, format="json")

    def test_new_google_user_is_customer(self):
        resp = self.post(claims())
        self.assertEqual(resp.status_code, 200, resp.content)
        user = User.objects.get(email="new@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.email_verified)
        self.assertEqual(SocialAccount.objects.filter(user=user).count(), 1)
        self.assertTrue(resp.cookies["hotel_access"]["httponly"])

    def test_existing_email_is_linked_not_duplicated(self):
        existing = make_user("new@example.com", email_verified_at="2026-01-01T00:00:00Z")
        self.post(claims())
        self.post(claims())  # login kedua
        self.assertEqual(User.objects.filter(email="new@example.com").count(), 1)
        self.assertEqual(SocialAccount.objects.filter(user=existing).count(), 1)
        existing.refresh_from_db()
        self.assertTrue(existing.check_password(STRONG))  # akun terverifikasi tidak disentuh

    def test_unverified_existing_account_loses_password_on_link(self):
        squatter = make_user("new@example.com")  # didaftarkan pihak lain, belum terverifikasi
        self.post(claims())
        squatter.refresh_from_db()
        self.assertFalse(squatter.has_usable_password())

    def test_staff_cannot_login_with_google(self):
        for role, email in [(Role.ADMIN, "a@example.com"), (Role.RECEPTIONIST, "r@example.com")]:
            make_user(email, role=role)
            self.assertEqual(self.post(claims(sub=f"s-{role}", email=email)).status_code, 403)
        self.assertFalse(SocialAccount.objects.exists())

    def test_unverified_google_email_rejected(self):
        self.assertEqual(self.post(claims(verified=False)).status_code, 403)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_linked_account_of_staff_is_blocked_even_if_role_changed(self):
        user = make_user("new@example.com", email_verified_at="2026-01-01T00:00:00Z")
        self.post(claims())
        User.objects.filter(pk=user.pk).update(role=Role.ADMIN)
        self.assertEqual(self.post(claims()).status_code, 403)

    def test_role_cannot_be_injected_via_request(self):
        with mock.patch(PATCH, return_value=claims()):
            APIClient().post(URL, {**BODY, "role": "admin"}, format="json")
        self.assertEqual(User.objects.get(email="new@example.com").role, Role.CUSTOMER)
