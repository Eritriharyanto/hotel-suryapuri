from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.conf.urls.static import static
from django.urls import include, path

from apps.reservations.views import AvailabilityView


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/", health),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/rooms/availability/", AvailabilityView.as_view()),  # sebelum router /api/rooms/{id}/
    path("api/rooms/", include("apps.rooms.urls")),
    path("api/", include("apps.reservations.urls")),
    path("api/payments/", include("apps.payments.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/gallery/", include("apps.gallery.urls")),
    path("api/reviews/", include("apps.reviews.urls")),
    path("api/receptionist/", include("apps.operations.urls")),
    path("api/admin/", include("apps.accounts.admin_urls")),
    path("api/admin/", include("apps.rooms.admin_urls")),
    path("api/admin/", include("apps.promotions.admin_urls")),
    path("api/admin/", include("apps.reservations.admin_urls")),
    path("api/admin/", include("apps.payments.admin_urls")),
    path("api/admin/", include("apps.gallery.admin_urls")),
    path("api/admin/", include("apps.reviews.admin_urls")),
    path("api/admin/", include("apps.reports.urls")),
]

# Django Admin dimatikan secara default di production (lihat ENABLE_DJANGO_ADMIN).
if settings.ENABLE_DJANGO_ADMIN:
    urlpatterns += [path("django-admin/", admin.site.urls)]

# Dev saja: layani berkas unggahan lokal. Production memakai S3/CDN (IMAGE_STORAGE_CLASS).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
