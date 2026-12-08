from django.contrib import admin

from .models import Payment, PaymentEvent, Refund

admin.site.register(Payment)
admin.site.register(PaymentEvent)
admin.site.register(Refund)
