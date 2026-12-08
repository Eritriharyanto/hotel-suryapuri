import logging

import requests
from django.conf import settings
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from rest_framework.exceptions import APIException

from apps.core.exceptions import Unauthorized

logger = logging.getLogger("security.auth")
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


class GoogleUnavailable(APIException):
    status_code = 503
    default_detail = "Layanan Google sedang tidak dapat dihubungi."
    default_code = "google_unavailable"


def exchange_code_for_claims(*, code, code_verifier, nonce=None) -> dict:
    """Authorization Code + PKCE: tukar code (secret hanya di backend) lalu verifikasi id_token."""
    try:
        resp = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,  # dari config, bukan input klien
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
            timeout=10,
        )
    except requests.RequestException:
        logger.error("google_token_exchange_unreachable")
        raise GoogleUnavailable()
    if resp.status_code != 200:
        logger.warning("google_token_exchange_rejected status=%s", resp.status_code)
        raise Unauthorized("Kode login Google tidak valid.")
    try:
        # memverifikasi signature, iss, aud, dan exp
        claims = id_token.verify_oauth2_token(
            resp.json().get("id_token", ""), google_requests.Request(), settings.GOOGLE_CLIENT_ID
        )
    except ValueError:
        raise Unauthorized("Token Google tidak valid.")
    if nonce and claims.get("nonce") != nonce:
        raise Unauthorized("Token Google tidak valid.")
    return claims
