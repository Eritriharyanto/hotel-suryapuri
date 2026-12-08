import re

from rest_framework import serializers

from .models import User

_PHONE_RE = re.compile(r"^\+?\d{8,15}$")


def normalize_phone(value):
    cleaned = re.sub(r"[\s\-().]", "", value or "")
    if cleaned and not _PHONE_RE.match(cleaned):
        raise serializers.ValidationError("Nomor telepon tidak valid.")
    return cleaned


class NormalizedEmailField(serializers.EmailField):
    def to_internal_value(self, data):
        return super().to_internal_value(data).strip().lower()


class UserSerializer(serializers.ModelSerializer):
    email_verified = serializers.BooleanField(read_only=True)
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "name", "email", "phone", "role", "email_verified", "has_password", "created_at"]
        read_only_fields = fields

    def get_has_password(self, obj):
        return obj.has_usable_password()


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Hanya name & phone. Email/role tidak dapat diubah lewat endpoint ini."""

    class Meta:
        model = User
        fields = ["name", "phone"]

    def validate_phone(self, value):
        return normalize_phone(value)


class RegisterSerializer(serializers.Serializer):
    # Field lain (mis. "role") yang dikirim klien diabaikan.
    name = serializers.CharField(max_length=150)
    email = NormalizedEmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=20, default="")

    def validate_phone(self, value):
        return normalize_phone(value)


class LoginSerializer(serializers.Serializer):
    email = NormalizedEmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False, max_length=128)


class ForgotPasswordSerializer(serializers.Serializer):
    email = NormalizedEmailField(max_length=254)


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False, max_length=128)


class GoogleLoginSerializer(serializers.Serializer):
    code = serializers.CharField()
    code_verifier = serializers.CharField(min_length=43, max_length=128)
    nonce = serializers.CharField(required=False, allow_blank=True)


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "name", "email", "phone", "role", "is_active", "email_verified_at", "created_at"]
        read_only_fields = ["id", "email", "role", "email_verified_at", "created_at"]

    def validate_phone(self, value):
        return normalize_phone(value)

    def validate_is_active(self, value):
        request = self.context.get("request")
        if not value and request and self.instance and self.instance.pk == request.user.pk:
            raise serializers.ValidationError("Anda tidak dapat menonaktifkan akun sendiri.")
        return value


class ReceptionistCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = NormalizedEmailField(max_length=254)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=20, default="")

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email sudah terdaftar.")
        return value

    def validate_phone(self, value):
        return normalize_phone(value)
