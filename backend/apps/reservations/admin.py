from django.contrib import admin

from .models import CancellationPolicy, HotelSettings, Reservation, ReservationRoom

admin.site.register(HotelSettings)
admin.site.register(CancellationPolicy)
admin.site.register(Reservation)
admin.site.register(ReservationRoom)
