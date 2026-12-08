import logging

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from ..models import Role, SocialAccount, SocialProvider, User
from .sessions import revoke_all_sessions

logger = logging.getLogger("security.auth")
DENIED = "Akun ini tidak dapat masuk menggunakan Google."


def _is_true(value):
    return value is True or str(value).lower() == "true"


def login_with_google(claims: dict) -> User:
    try:
        return _login(claims)
    except IntegrityError:  # dua request bersamaan; unique constraint menang, ulangi sekali
        return _login(claims)


def _login(claims):
    sub = str(claims.get("sub") or "")
    email = str(claims.get("email") or "").strip().lower()
    if not sub or not email:
        raise ValidationError({"code": ["Data akun Google tidak lengkap."]})
    email_verified = _is_true(claims.get("email_verified"))

    with transaction.atomic():
        social = (
            SocialAccount.objects.select_related("user")
            .filter(provider=SocialProvider.GOOGLE, provider_account_id=sub)
            .first()
        )
        if social:
            user = social.user
            if user.role != Role.CUSTOMER or not user.is_active:
                raise PermissionDenied(DENIED)
            return user

        user = User.objects.filter(email=email).first()
        if user:
            # Staff tidak pernah bisa login via Google; email harus terverifikasi oleh Google.
            if user.role != Role.CUSTOMER or not user.is_active or not email_verified:
                logger.warning("google_link_denied user=%s", user.pk)
                raise PermissionDenied(DENIED)
            if user.email_verified_at is None:
                # Cegah pre-hijacking: akun yang didaftarkan pihak lain dengan email ini
                # (belum terverifikasi) kehilangan password & sesinya saat pemilik asli login via Google.
                user.set_unusable_password()
                user.email_verified_at = timezone.now()
                user.save(update_fields=["password", "email_verified_at", "updated_at"])
                revoke_all_sessions(user)
            SocialAccount.objects.create(
                user=user, provider=SocialProvider.GOOGLE, provider_account_id=sub
            )
            logger.info("google_linked user=%s", user.pk)
            return user

        if not email_verified:
            raise PermissionDenied(DENIED)
        user = User.objects.create_user(
            email=email,
            password=None,
            name=(claims.get("name") or email.split("@")[0])[:150],
            email_verified_at=timezone.now(),
        )  # role selalu customer
        SocialAccount.objects.create(user=user, provider=SocialProvider.GOOGLE, provider_account_id=sub)
        logger.info("google_registered user=%s", user.pk)
        return user
