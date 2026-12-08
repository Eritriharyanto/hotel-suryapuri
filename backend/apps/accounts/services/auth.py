import logging

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import serializers

from apps.core.emailing import queue_email
from apps.core.exceptions import Unauthorized

from ..models import User
from .sessions import revoke_all_sessions

logger = logging.getLogger("security.auth")
VERIFY_SALT = "accounts.email-verify"


# ------------------------------------------------------------------ helpers
def _password_errors(password, user):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": list(exc.messages)})


def validate_new_password(password, user, field="new_password"):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({field: list(exc.messages)})


# ------------------------------------------------------------------ register / verify
def register_customer(*, name, email, password, phone=""):
    """Selalu membuat role=customer. Respons ke klien sama walau email sudah terdaftar
    (mencegah enumerasi email); pemilik email diberi tahu lewat email."""
    _password_errors(password, User(name=name, email=email))
    user = None
    if not User.objects.filter(email=email).exists():
        try:
            with transaction.atomic():
                user = User.objects.create_user(email=email, password=password, name=name, phone=phone)
        except IntegrityError:
            user = None  # race: dibuat bersamaan
    if user is None:
        queue_email(
            "Percobaan pendaftaran dengan email Anda",
            "Seseorang mencoba mendaftar dengan email ini, padahal akun sudah ada.\n"
            f"Jika itu Anda, silakan login atau reset password di {settings.FRONTEND_URL}/forgot-password.\n"
            "Jika bukan Anda, abaikan email ini.",
            email,
        )
        logger.info("register_existing_email")
        return None
    send_verification_email(user)
    logger.info("register_success user=%s", user.pk)
    return user


def send_verification_email(user):
    token = signing.dumps({"uid": str(user.pk)}, salt=VERIFY_SALT)
    queue_email(
        "Verifikasi email Anda",
        f"Halo {user.name},\n\nVerifikasi email Anda melalui tautan berikut "
        f"(berlaku 48 jam):\n{settings.FRONTEND_URL}/verify-email?token={token}\n",
        user.email,
    )


def verify_email(token):
    try:
        data = signing.loads(token, salt=VERIFY_SALT, max_age=settings.EMAIL_VERIFY_MAX_AGE)
        user = User.objects.get(pk=data["uid"])
    except (signing.BadSignature, User.DoesNotExist, KeyError):
        raise serializers.ValidationError({"token": ["Token tidak valid atau sudah kedaluwarsa."]})
    if user.email_verified_at is None:  # idempoten
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at", "updated_at"])
    return user


# ------------------------------------------------------------------ login
def authenticate_credentials(*, email, password):
    user = authenticate(username=email.strip().lower(), password=password)
    if user is None:
        logger.warning("login_failed")
        raise Unauthorized("Email atau password salah.")
    logger.info("login_success user=%s role=%s", user.pk, user.role)
    return user


# ------------------------------------------------------------------ password
def change_password(*, user, old_password, new_password):
    if user.has_usable_password():
        if not old_password or not user.check_password(old_password):
            raise serializers.ValidationError({"old_password": ["Password lama salah."]})
    validate_new_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_all_sessions(user)
    logger.info("password_changed user=%s", user.pk)


def request_password_reset(*, email):
    """Selalu diam-diam sukses agar tidak membocorkan email terdaftar."""
    user = User.objects.filter(email=email, is_active=True).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    queue_email(
        "Reset password",
        f"Halo {user.name},\n\nReset password melalui tautan berikut (berlaku 1 jam, sekali pakai):\n"
        f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}\n\n"
        "Jika bukan Anda yang meminta, abaikan email ini.",
        user.email,
    )
    logger.info("password_reset_requested user=%s", user.pk)


def reset_password(*, uid, token, new_password):
    invalid = serializers.ValidationError({"token": ["Tautan reset tidak valid atau sudah kedaluwarsa."]})
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError, DjangoValidationError):
        raise invalid
    if not default_token_generator.check_token(user, token):
        raise invalid
    validate_new_password(new_password, user)
    user.set_password(new_password)
    if user.email_verified_at is None:  # reset via email membuktikan kepemilikan email
        user.email_verified_at = timezone.now()
    user.save(update_fields=["password", "email_verified_at", "updated_at"])
    revoke_all_sessions(user)
    logger.info("password_reset_done user=%s", user.pk)
    return user
