from django.contrib.auth.models import update_last_login
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from ..cookies import set_auth_cookies


def attach_session(response, user):
    """Buat token baru untuk user dan pasang sebagai httpOnly cookie."""
    refresh = RefreshToken.for_user(user)
    set_auth_cookies(response, refresh.access_token, refresh)
    update_last_login(None, user)
    return response


def revoke_all_sessions(user):
    """Blacklist semua refresh token milik user (mis. setelah ganti/reset password)."""
    outstanding = OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=t) for t in outstanding], ignore_conflicts=True
    )
