from rest_framework import serializers

from apps.rooms.models import RoomImage, RoomType

from .models import GalleryImage
from .services.images import ImageRejected, store_image


class PublicGallerySerializer(serializers.ModelSerializer):
    class Meta:
        model = GalleryImage
        fields = ["id", "title", "caption", "alt_text", "image_url"]


class GalleryImageSerializer(serializers.ModelSerializer):
    # FileField (bukan ImageField): validasi isi dilakukan sendiri lewat Pillow.
    image = serializers.FileField(write_only=True, required=False)
    # default=True eksplisit: pada multipart, boolean yang tidak dikirim kalau tidak begini dianggap False.
    is_active = serializers.BooleanField(default=True)

    class Meta:
        model = GalleryImage
        fields = ["id", "title", "caption", "alt_text", "image_url", "sort_order", "is_active", "image", "created_at"]
        read_only_fields = ["id", "image_url", "created_at"]

    def validate(self, attrs):
        if self.instance is None and "image" not in attrs:
            raise serializers.ValidationError({"image": ["Berkas gambar wajib diisi."]})
        if self.instance is None and GalleryImage.objects.count() >= 30:
            raise serializers.ValidationError("Maksimal 30 foto galeri.")
        return attrs

    def create(self, validated_data):
        upload = validated_data.pop("image")
        try:
            url, key = store_image(upload, "gallery")
        except ImageRejected as exc:
            raise serializers.ValidationError({"image": [str(exc)]}) from exc
        return GalleryImage.objects.create(image_url=url, storage_key=key, **validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("image", None)  # ganti gambar = hapus lalu unggah baru
        return super().update(instance, validated_data)


class RoomImageAdminSerializer(serializers.ModelSerializer):
    image = serializers.FileField(write_only=True, required=False)
    room_type = serializers.PrimaryKeyRelatedField(queryset=RoomType.objects.all())

    class Meta:
        model = RoomImage
        fields = ["id", "room_type", "image_url", "alt_text", "sort_order", "image"]
        read_only_fields = ["id", "image_url"]

    def validate(self, attrs):
        if self.instance is None:
            if "image" not in attrs:
                raise serializers.ValidationError({"image": ["Berkas gambar wajib diisi."]})
            if RoomImage.objects.filter(room_type=attrs["room_type"]).count() >= 10:
                raise serializers.ValidationError("Maksimal 10 foto per tipe kamar.")
        elif "room_type" in attrs and attrs["room_type"] != self.instance.room_type:
            raise serializers.ValidationError({"room_type": ["Tipe kamar tidak dapat dipindah."]})
        return attrs

    def create(self, validated_data):
        upload = validated_data.pop("image")
        try:
            url, key = store_image(upload, f"rooms/{validated_data['room_type'].pk}")
        except ImageRejected as exc:
            raise serializers.ValidationError({"image": [str(exc)]}) from exc
        return RoomImage.objects.create(image_url=url, storage_key=key, **validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("image", None)
        return super().update(instance, validated_data)
