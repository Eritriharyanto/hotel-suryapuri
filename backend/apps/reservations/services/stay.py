from django.utils import timezone
from rest_framework.exceptions import ValidationError
from datetime import timedelta


def validate_stay(check_in, check_out, guest_count, hotel_settings, *, now=None):
    errors = {}
    today = timezone.localdate(now)
    if check_in < today:
        errors["check_in_date"] = ["Tanggal check-in tidak boleh di masa lalu."]
    elif check_in > today + timedelta(days=hotel_settings.max_advance_days):
        errors["check_in_date"] = [f"Reservasi maksimal {hotel_settings.max_advance_days} hari ke depan."]
    if check_out <= check_in:
        errors["check_out_date"] = ["Tanggal check-out harus setelah tanggal check-in."]
    elif (check_out - check_in).days > hotel_settings.max_nights:
        errors["check_out_date"] = [f"Maksimal menginap {hotel_settings.max_nights} malam."]
    if guest_count < 1:
        errors["guest_count"] = ["Jumlah tamu minimal 1."]
    if errors:
        raise ValidationError(errors)
    return (check_out - check_in).days
