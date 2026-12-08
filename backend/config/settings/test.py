import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-not-for-production-0123456789abcdef")
# Phase 3 memakai fitur khusus PostgreSQL (exclusion constraint), jadi test WAJIB di PostgreSQL.
os.environ.setdefault("DATABASE_URL", "postgres://hotel:hotel@localhost:5432/hotel")

from .base import *  # noqa

DEBUG = False
AUTH_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # hanya untuk kecepatan test
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
FRONTEND_URL = "http://frontend.test"
GOOGLE_CLIENT_ID = "test-client-id"

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa
    "DEFAULT_THROTTLE_RATES": {k: "100000/min" for k in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]},  # noqa
}

PAYMENT_GATEWAY_CLASS = "apps.payments.tests.fake.FakeGateway"
MIDTRANS_SERVER_KEY = "test-server-key"

FIELD_ENCRYPTION_KEY = "h-4ApNbwyBDWNlTdAGVBqRT1dvjKKrfp_vJ35m78Lg8="

import tempfile  # noqa: E402

MEDIA_ROOT = tempfile.mkdtemp(prefix="hotel-test-media-")
IMAGE_PUBLIC_BASE_URL = "http://media.test"
