from django.core import mail
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Role, User

STRONG = "Tr0ub4dor-horse-battery"


def make_user(email="user@example.com", role=Role.CUSTOMER, password=STRONG, **kw):
    return User.objects.create_user(
        email=email, password=password, name=kw.pop("name", "Test User"), role=role, **kw
    )


class AuthTestCase(APITestCase):
    def login(self, email, password=STRONG, client=None):
        client = client or self.client
        resp = client.post("/api/auth/login/", {"email": email, "password": password}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        return resp

    def csrf_client(self):
        """Client yang benar-benar memeriksa CSRF."""
        client = APIClient(enforce_csrf_checks=True)
        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        return client, {"HTTP_X_CSRFTOKEN": token}

    def last_mail_link(self):
        return mail.outbox[-1].body
