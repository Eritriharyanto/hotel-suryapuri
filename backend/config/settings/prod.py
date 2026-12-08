from .base import *  # noqa

import sentry_sdk

if DEBUG:
    raise RuntimeError("DEBUG tidak boleh aktif di production.")

SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
AUTH_COOKIE_SECURE = True

# Gateway palsu (modul tests) tidak boleh aktif di production; Midtrans butuh kredensial.
if PAYMENT_GATEWAY_CLASS.startswith("apps.payments.tests"):
    raise RuntimeError("PAYMENT_GATEWAY_CLASS tidak boleh gateway palsu di production.")
if PAYMENT_GATEWAY_CLASS.endswith("MidtransGateway") and not (MIDTRANS_SERVER_KEY and MIDTRANS_CLIENT_KEY):
    raise RuntimeError("MIDTRANS_SERVER_KEY dan MIDTRANS_CLIENT_KEY wajib diisi di production.")

if not FIELD_ENCRYPTION_KEY:
    raise RuntimeError("FIELD_ENCRYPTION_KEY wajib diisi di production (data identitas tamu dienkripsi).")

SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        send_default_pii=False,
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0),
    )

# Pembayaran production harus lewat gateway nyata dan kunci terisi.
if not MIDTRANS_SERVER_KEY and PAYMENT_GATEWAY_CLASS.endswith("MidtransGateway"):
    raise RuntimeError("MIDTRANS_SERVER_KEY wajib diisi di production.")
if "tests" in PAYMENT_GATEWAY_CLASS or "fake" in PAYMENT_GATEWAY_CLASS.lower():
    raise RuntimeError("Gateway palsu tidak boleh dipakai di production.")
