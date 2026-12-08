from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel


class IdentityType(models.TextChoices):
    KTP = "ktp", "KTP"
    PASSPORT = "passport", "Paspor"
    SIM = "sim", "SIM"


class CheckIn(TimeStampedModel):
    reservation = models.OneToOneField("reservations.Reservation", on_delete=models.PROTECT, related_name="check_in")
    receptionist = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    check_in_at = models.DateTimeField()
    identity_type = models.CharField(max_length=20, choices=IdentityType.choices)
    # Nomor identitas LENGKAP hanya tersimpan terenkripsi; API hanya menampilkan 4 digit terakhir.
    identity_number_encrypted = models.TextField()
    identity_last4 = models.CharField(max_length=4)
    notes = models.TextField(blank=True)
    early_override_reason = models.CharField(max_length=200, blank=True)  # terisi bila admin mengizinkan check-in lebih awal

    class Meta:
        db_table = "check_ins"
        constraints = [models.CheckConstraint(condition=Q(identity_type__in=IdentityType.values), name="checkin_identity_type_valid")]


class CheckOut(TimeStampedModel):
    reservation = models.OneToOneField("reservations.Reservation", on_delete=models.PROTECT, related_name="check_out")
    receptionist = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    check_out_at = models.DateTimeField()
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "check_outs"


class AuditLog(models.Model):
    """Jejak aksi staf. Hanya ditambah, tidak pernah diubah lewat aplikasi."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    actor_role = models.CharField(max_length=20)
    action = models.CharField(max_length=40)
    target_type = models.CharField(max_length=30)
    target_id = models.CharField(max_length=64)
    metadata = models.JSONField(default=dict)  # TIDAK boleh berisi data sensitif (nomor identitas, token)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["target_type", "target_id"], name="audit_target_idx"),
            models.Index(fields=["-created_at"], name="audit_created_idx"),
        ]
