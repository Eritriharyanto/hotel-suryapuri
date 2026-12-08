from django.db import models
from django.db.models import F, Q

from apps.core.models import TimeStampedModel


class Promotion(TimeStampedModel):
    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Percent"
        FIXED = "fixed", "Fixed amount"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    code = models.CharField(max_length=40, unique=True)  # selalu UPPERCASE
    name = models.CharField(max_length=150)
    discount_type = models.CharField(max_length=10, choices=DiscountType.choices)
    discount_value = models.DecimalField(max_digits=14, decimal_places=2)
    max_discount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    quota = models.PositiveIntegerField(null=True, blank=True)  # null = tak terbatas
    used_count = models.PositiveIntegerField(default=0)
    per_user_limit = models.PositiveSmallIntegerField(default=1)
    minimum_transaction = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        db_table = "promotions"
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="promo_dates_valid"),
            models.CheckConstraint(condition=Q(discount_value__gt=0), name="promo_value_positive"),
            models.CheckConstraint(
                condition=~Q(discount_type="percent") | Q(discount_value__lte=100), name="promo_percent_max_100"
            ),
            models.CheckConstraint(
                condition=Q(quota__isnull=True) | Q(used_count__lte=F("quota")), name="promo_used_within_quota"
            ),
        ]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.code
