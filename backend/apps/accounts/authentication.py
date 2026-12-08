from django.conf import settings
from rest_framework import exceptions
from rest_framework.authentication import CSRFCheck
from rest_framework.permissions import SAFE_METHODS
from rest_framework_simplejwt.authentication import JWTAuthentication


def enforce_csrf(request):
    """Validasi CSRF (double-submit). Wajib untuk request tidak-aman yang memakai cookie."""
    check = CSRFCheck(lambda r: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF gagal: {reason}")


class CookieJWTAuthentication(JWTAuthentication):
    """Membaca access token dari httpOnly cookie (bukan header Authorization)."""

    def authenticate(self, request):
        raw_token = request.COOKIES.get(settings.AUTH_COOKIE_ACCESS)
        if not raw_token:
            return None
        validated = self.get_validated_token(raw_token)
        user = self.get_user(validated)  # menolak user non-aktif
        if request.method not in SAFE_METHODS:
            enforce_csrf(request)
        return user, validated
