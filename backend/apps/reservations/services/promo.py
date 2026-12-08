from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.promotions.models import Promotion

from ..models import PromotionUsage

GENERIC = "Kode promo tidak valid atau tidak berlaku."


def _fail(message=GENERIC):
    raise ValidationError({"promo_code": [message]})


def check_promotion(promo, user, subtotal, *, today):
    if promo is None or promo.status != Promotion.Status.ACTIVE:
        _fail()
    if not (promo.start_date <= today <= promo.end_date):
        _fail()
    if promo.quota is not None and promo.used_count >= promo.quota:
        _fail()
    if subtotal < promo.minimum_transaction:
        _fail(f"Minimum transaksi untuk promo ini Rp{promo.minimum_transaction:,.0f}.")
    used = PromotionUsage.objects.filter(promotion=promo, user=user, released_at__isnull=True).count()
    if used >= promo.per_user_limit:
        _fail("Promo ini sudah pernah Anda pakai.")


def find_for_quote(code, user, subtotal, *, now=None):
    """Validasi tanpa mengunci/mengklaim kuota (untuk pratinjau harga)."""
    today = timezone.localdate(now)
    promo = Promotion.objects.filter(code=code.strip().upper()).first()
    check_promotion(promo, user, subtotal, today=today)
    return promo


def claim(code, user, subtotal, *, now=None):
    """Validasi + klaim kuota secara atomik. Harus dipanggil di dalam transaksi."""
    today = timezone.localdate(now)
    promo = Promotion.objects.select_for_update().filter(code=code.strip().upper()).first()  # serialisasi per promo
    check_promotion(promo, user, subtotal, today=today)
    updated = Promotion.objects.filter(pk=promo.pk).filter(
        Q(quota__isnull=True) | Q(used_count__lt=F("quota"))
    ).update(used_count=F("used_count") + 1)
    if updated != 1:
        _fail()
    return promo


def release(reservation, *, now=None):
    """Kembalikan kuota saat reservasi expired/cancelled (idempoten)."""
    usage = PromotionUsage.objects.select_for_update().filter(reservation=reservation, released_at__isnull=True).first()
    if usage is None:
        return
    usage.released_at = now or timezone.now()
    usage.save(update_fields=["released_at"])
    Promotion.objects.filter(pk=usage.promotion_id, used_count__gt=0).update(used_count=F("used_count") - 1)


def reclaim(reservation):
    """Pembayaran terlambat mengaktifkan kembali reservasi: ambil lagi kuota bila masih ada.
    Diskon tetap dihormati (pelanggan sudah membayar harga diskon) walau kuota sudah penuh."""
    usage = PromotionUsage.objects.select_for_update().filter(reservation=reservation, released_at__isnull=False).first()
    if usage is None:
        return True
    usage.released_at = None
    usage.save(update_fields=["released_at"])
    with transaction.atomic():
        ok = Promotion.objects.filter(pk=usage.promotion_id).filter(
            Q(quota__isnull=True) | Q(used_count__lt=F("quota"))
        ).update(used_count=F("used_count") + 1)
    return bool(ok)
