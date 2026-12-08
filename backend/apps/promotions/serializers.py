from rest_framework import serializers

from .models import Promotion


class PromotionAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Promotion
        fields = [
            "id", "code", "name", "discount_type", "discount_value", "max_discount", "start_date", "end_date",
            "quota", "used_count", "per_user_limit", "minimum_transaction", "status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "used_count", "created_at", "updated_at"]

    def validate_code(self, value):
        value = value.strip().upper()
        qs = Promotion.objects.filter(code=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Kode promo sudah dipakai.")
        return value

    def validate(self, attrs):
        get = lambda k: attrs.get(k, getattr(self.instance, k, None))  # noqa: E731
        if get("end_date") and get("start_date") and get("end_date") < get("start_date"):
            raise serializers.ValidationError({"end_date": ["Tanggal akhir sebelum tanggal mulai."]})
        if get("discount_value") is not None and get("discount_value") <= 0:
            raise serializers.ValidationError({"discount_value": ["Nilai diskon harus > 0."]})
        if get("discount_type") == "percent" and get("discount_value") is not None and get("discount_value") > 100:
            raise serializers.ValidationError({"discount_value": ["Persen maksimal 100."]})
        quota = get("quota")
        if quota is not None and self.instance and quota < self.instance.used_count:
            raise serializers.ValidationError({"quota": ["Kuota lebih kecil dari jumlah yang sudah terpakai."]})
        return attrs
