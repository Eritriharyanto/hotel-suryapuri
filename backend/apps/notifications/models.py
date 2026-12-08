from django.conf import settings
from django.db import models


class NotificationType(models.TextChoices):
    RESERVATION_CREATED = "reservation_created", "Reservation created"
    RESERVATION_CONFIRMED = "reservation_confirmed", "Reservation confirmed"
    RESERVATION_CANCELLED = "reservation_cancelled", "Reservation cancelled"
    RESERVATION_EXPIRED = "reservation_expired", "Reservation expired"
    PAYMENT_PAID = "payment_paid", "Payment paid"
    PAYMENT_FAILED = "payment_failed", "Payment failed"
    REFUND_REQUESTED = "refund_requested", "Refund requested"
    REFUND_COMPLETED = "refund_completed", "Refund completed"
    REFUND_MANUAL = "refund_manual", "Refund needs manual handling"
    CHECK_IN = "check_in", "Check-in"
    CHECK_OUT = "check_out", "Check-out"
    ADMIN_ALERT = "admin_alert", "Admin alert"


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=150)
    message = models.TextField()
    type = models.CharField(max_length=40, choices=NotificationType.choices)
    data = models.JSONField(default=dict, blank=True)  # mis. reservation_id untuk deep link
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"], name="notif_user_read_idx")]
