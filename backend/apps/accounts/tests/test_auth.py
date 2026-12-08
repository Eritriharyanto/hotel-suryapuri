import re

from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import Role, User

from .base import STRONG, AuthTestCase, make_user


class RegisterTests(AuthTestCase):
    def payload(self, **kw):
        return {"name": "Budi", "email": "Budi@Example.com", "password": STRONG, **kw}

    def test_register_creates_customer_and_forces_role(self):
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                "/api/auth/register/", self.payload(role="admin", is_superuser=True), format="json"
            )
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(email="budi@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password(STRONG))
        self.assertNotIn(STRONG, user.password)  # ter-hash
        self.assertEqual(len(mail.outbox), 1)

    def test_duplicate_email_case_insensitive_no_second_user_and_no_leak(self):
        make_user("budi@example.com")
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post("/api/auth/register/", self.payload(), format="json")
        self.assertEqual(resp.status_code, 201)  # respons sama -> tidak membocorkan
        self.assertEqual(User.objects.filter(email__iexact="budi@example.com").count(), 1)

    def test_weak_password_rejected(self):
        resp = self.client.post("/api/auth/register/", self.payload(password="12345678"), format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], "validation_error")

    def test_verify_email(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post("/api/auth/register/", self.payload(), format="json")
        token = re.search(r"token=(\S+)", mail.outbox[-1].body).group(1)
        resp = self.client.post("/api/auth/verify-email/", {"token": token}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(User.objects.get(email="budi@example.com").email_verified)
        bad = self.client.post("/api/auth/verify-email/", {"token": "salah"}, format="json")
        self.assertEqual(bad.status_code, 400)


class LoginTests(AuthTestCase):
    def test_login_sets_httponly_cookies_and_no_token_in_body(self):
        make_user()
        resp = self.login("user@example.com")
        self.assertNotIn("access", resp.json())
        self.assertNotIn("refresh", resp.json())
        for name in ("hotel_access", "hotel_refresh"):
            self.assertTrue(resp.cookies[name]["httponly"])
        self.assertEqual(resp.cookies["hotel_refresh"]["path"], "/api/auth/")
        self.assertEqual(self.client.get("/api/auth/me/").json()["email"], "user@example.com")

    def test_invalid_login_generic_error(self):
        make_user()
        wrong_pw = self.client.post("/api/auth/login/", {"email": "user@example.com", "password": "x" * 12}, format="json")
        no_user = self.client.post("/api/auth/login/", {"email": "none@example.com", "password": "x" * 12}, format="json")
        self.assertEqual(wrong_pw.status_code, 401)
        self.assertEqual(wrong_pw.json()["message"], no_user.json()["message"])

    def test_inactive_user_cannot_login(self):
        make_user(is_active=False)
        resp = self.client.post("/api/auth/login/", {"email": "user@example.com", "password": STRONG}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_stale_cookie_does_not_break_public_endpoints(self):
        self.client.cookies["hotel_access"] = "garbage"
        self.assertEqual(self.client.get("/api/rooms/").status_code, 200)

    def test_profile_update_cannot_change_role_or_email(self):
        make_user()
        self.login("user@example.com")
        resp = self.client.patch(
            "/api/auth/me/", {"name": "Baru", "phone": "0812-3456-7890", "role": "admin", "email": "x@y.com"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        user = User.objects.get(pk=resp.json()["id"])
        self.assertEqual((user.name, user.phone, user.role, user.email), ("Baru", "081234567890", "customer", "user@example.com"))


class CsrfAndSessionTests(AuthTestCase):
    def test_cookie_authenticated_post_requires_csrf(self):
        make_user()
        client, headers = self.csrf_client()
        self.login("user@example.com", client=client)
        body = {"old_password": STRONG, "new_password": "An0ther-Str0ng-Pass"}
        self.assertEqual(client.post("/api/auth/change-password/", body, format="json").status_code, 403)
        ok = client.post("/api/auth/change-password/", body, format="json", **headers)
        self.assertEqual(ok.status_code, 200, ok.content)

    def test_refresh_rotates_and_logout_revokes(self):
        make_user()
        client, headers = self.csrf_client()
        self.login("user@example.com", client=client)
        old_refresh = client.cookies["hotel_refresh"].value

        self.assertEqual(client.post("/api/auth/refresh/", format="json").status_code, 403)  # tanpa CSRF
        resp = client.post("/api/auth/refresh/", format="json", **headers)
        self.assertEqual(resp.status_code, 200, resp.content)
        new_refresh = client.cookies["hotel_refresh"].value
        self.assertNotEqual(old_refresh, new_refresh)

        # refresh lama sudah di-blacklist setelah rotasi
        replay = APIClient(enforce_csrf_checks=True)
        token = replay.get("/api/auth/csrf/").json()["csrfToken"]
        replay.cookies["hotel_refresh"] = old_refresh
        self.assertEqual(replay.post("/api/auth/refresh/", format="json", HTTP_X_CSRFTOKEN=token).status_code, 401)

        out = client.post("/api/auth/logout/", format="json", **headers)
        self.assertEqual(out.status_code, 200)
        replay.cookies["hotel_refresh"] = new_refresh
        self.assertEqual(replay.post("/api/auth/refresh/", format="json", HTTP_X_CSRFTOKEN=token).status_code, 401)

    def test_change_password_revokes_other_sessions(self):
        make_user()
        other = APIClient()
        self.login("user@example.com", client=other)
        other_refresh = other.cookies["hotel_refresh"].value
        self.login("user@example.com")
        self.client.post("/api/auth/change-password/", {"old_password": STRONG, "new_password": "An0ther-Str0ng-Pass"}, format="json")
        probe, headers = self.csrf_client()
        probe.cookies["hotel_refresh"] = other_refresh
        self.assertEqual(probe.post("/api/auth/refresh/", format="json", **headers).status_code, 401)


class PasswordResetTests(AuthTestCase):
    def test_forgot_password_same_response_and_reset_flow(self):
        make_user()
        with self.captureOnCommitCallbacks(execute=True):
            known = self.client.post("/api/auth/forgot-password/", {"email": "user@example.com"}, format="json")
        unknown = self.client.post("/api/auth/forgot-password/", {"email": "ghost@example.com"}, format="json")
        self.assertEqual(known.json(), unknown.json())
        self.assertEqual(len(mail.outbox), 1)

        m = re.search(r"uid=(\S+)&token=(\S+)", mail.outbox[0].body)
        uid, token = m.group(1), m.group(2)
        new_pw = "Br4nd-New-Passw0rd"
        ok = self.client.post("/api/auth/reset-password/", {"uid": uid, "token": token, "new_password": new_pw}, format="json")
        self.assertEqual(ok.status_code, 200, ok.content)
        self.login("user@example.com", new_pw)
        # token sekali pakai
        again = self.client.post("/api/auth/reset-password/", {"uid": uid, "token": token, "new_password": "Y3t-Another-Pass!"}, format="json")
        self.assertEqual(again.status_code, 400)

    def test_reset_with_bad_token_rejected(self):
        user = make_user()
        resp = self.client.post("/api/auth/reset-password/", {"uid": "abc", "token": "bad", "new_password": STRONG}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(User.objects.get(pk=user.pk).check_password(STRONG))
