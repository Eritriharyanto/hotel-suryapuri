from django.urls import path
from rest_framework.routers import SimpleRouter

from . import admin_views

router = SimpleRouter()
router.register("users", admin_views.AdminUserViewSet, basename="admin-users")

urlpatterns = [
    path("receptionists/", admin_views.ReceptionistCreateView.as_view()),
    *router.urls,
]
