from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel


class Facility(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True)  # nama ikon, bukan file

    class Meta:
        db_table = "facilities"
        ordering = ["name"]

    def __str__(self):
        return self.name


class RoomType(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    capacity = models.PositiveSmallIntegerField()
    price_per_night = models.DecimalField(max_digits=14, decimal_places=2)
    size = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)  # m2
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    # Tabel penghubung sesuai desain: room_type_facilities (unique room_type_id + facility_id otomatis)
    facilities = models.ManyToManyField(
        Facility, related_name="room_types", blank=True, db_table="room_type_facilities"
    )

    class Meta:
        db_table = "room_types"
        ordering = ["price_per_night", "name"]
        constraints = [
            models.CheckConstraint(condition=Q(capacity__gt=0), name="room_types_capacity_positive"),
            models.CheckConstraint(condition=Q(price_per_night__gte=0), name="room_types_price_nonneg"),
        ]

    def __str__(self):
        return self.name


class Room(TimeStampedModel):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        OCCUPIED = "occupied", "Occupied"
        CLEANING = "cleaning", "Cleaning"
        # Diatur manual oleh resepsionis/admin: kamar TIDAK ditawarkan untuk pemesanan baru sampai dikembalikan ke available.
        UNAVAILABLE = "unavailable", "Unavailable"

    room_number = models.CharField(max_length=10, unique=True)
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT, related_name="rooms")
    floor = models.SmallIntegerField(null=True, blank=True)
    # Status OPERASIONAL saat ini (dashboard receptionist). Bukan dasar availability tanggal.
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    is_active = models.BooleanField(default=True)  # soft delete

    class Meta:
        db_table = "rooms"
        ordering = ["room_number"]
        indexes = [models.Index(fields=["room_type", "status"], name="rooms_type_status_idx")]

    def __str__(self):
        return self.room_number


class RoomImage(models.Model):
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name="images")
    image_url = models.URLField(max_length=500)  # URL Cloudinary/S3, bukan binary
    storage_key = models.CharField(max_length=255)  # public_id / key untuk penghapusan
    alt_text = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "room_images"
        ordering = ["sort_order", "id"]


class RoomBlock(TimeStampedModel):
    """Kamar diblokir untuk rentang tanggal (maintenance terjadwal, renovasi, dll). Rentang [) ."""

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="blocks")
    block_range = DateRangeField()
    reason = models.CharField(max_length=200)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "room_blocks"
        constraints = [
            ExclusionConstraint(
                name="room_blocks_no_overlap",
                expressions=[("room", RangeOperators.EQUAL), ("block_range", RangeOperators.OVERLAPS)],
            ),
            models.CheckConstraint(condition=Q(block_range__isempty=False), name="room_blocks_not_empty"),
        ]
