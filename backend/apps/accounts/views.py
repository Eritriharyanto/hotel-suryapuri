from django.conf import settings
from django.middleware.csrf import get_token
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import Unauthorized

from .authentication import enforce_csrf
from .cookies import clear_auth_cookies, set_auth_cookies
from .serializers import (
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    GoogleLoginSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)
from .services import auth as auth_service
from .services import google as google_service
from .services import social as social_service
from .services.sessions import attach_session
from .throttling import LoginEmailThrottle, LoginIPThrottle


class PublicAPIView(APIView):
    """Endpoint publik: tanpa autentikasi (cookie basi tidak boleh menghasilkan 401)."""

    authentication_classes = []
    permission_classes = [AllowAny]


def _ok(message):
    return Response({"detail": message})


class CsrfView(PublicAPIView):
    def get(self, request):
        return Response({"csrfToken": get_token(request._request)})  # middleware memasang cookie


class RegisterView(PublicAPIView):
    throttle_scope = "register"

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        auth_service.register_customer(**s.validated_data)
        return Response(
            {"detail": "Pendaftaran diproses. Silakan cek email untuk verifikasi."},
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(PublicAPIView):
    throttle_scope = "password_reset"

    def post(self, request):
        s = VerifyEmailSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        auth_service.verify_email(s.validated_data["token"])
        return _ok("Email berhasil diverifikasi.")


class LoginView(PublicAPIView):
    throttle_classes = [LoginIPThrottle, LoginEmailThrottle]

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = auth_service.authenticate_credentials(**s.validated_data)
        response = Response({"user": UserSerializer(user).data})  # token TIDAK ada di body
        return attach_session(response, user)


class GoogleLoginView(PublicAPIView):
    throttle_scope = "google"

    def post(self, request):
        s = GoogleLoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        claims = google_service.exchange_code_for_claims(
            code=s.validated_data["code"],
            code_verifier=s.validated_data["code_verifier"],
            nonce=s.validated_data.get("nonce") or None,
        )
        user = social_service.login_with_google(claims)
        return attach_session(Response({"user": UserSerializer(user).data}), user)


class RefreshView(PublicAPIView):
    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if not raw:
            raise Unauthorized("Sesi tidak ditemukan.")
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, InvalidToken, AuthenticationFailed):
            response = Response(
                {"code": "invalid_token", "message": "Sesi tidak valid, silakan login ulang.", "details": None},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_auth_cookies(response)
            return response
        data = serializer.validated_data
        response = _ok("Sesi diperbarui.")
        set_auth_cookies(response, data["access"], data["refresh"])  # refresh dirotasi
        return response


class LogoutView(PublicAPIView):
    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        response = _ok("Logout berhasil.")
        clear_auth_cookies(response)
        return response


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        s = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        auth_service.change_password(
            user=request.user,
            old_password=s.validated_data.get("old_password", ""),
            new_password=s.validated_data["new_password"],
        )
        return attach_session(_ok("Password diubah."), request.user)  # sesi ini tetap hidup


class ForgotPasswordView(PublicAPIView):
    throttle_scope = "password_reset"

    def post(self, request):
        s = ForgotPasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        auth_service.request_password_reset(email=s.validated_data["email"])
        return _ok("Jika email terdaftar, tautan reset telah dikirim.")


class ResetPasswordView(PublicAPIView):
    throttle_scope = "password_reset"

    def post(self, request):
        s = ResetPasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        auth_service.reset_password(**s.validated_data)
        return _ok("Password berhasil direset. Silakan login.")
