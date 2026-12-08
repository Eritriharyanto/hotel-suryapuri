from django.urls import path
from rest_framework.routers import SimpleRouter

from .admin_views import AdminCancellationPolicyViewSet, AdminSettingsView

router = SimpleRouter()
router.register("cancellation-policies", AdminCancellationPolicyViewSet, basename="admin-cancellation-policies")
urlpatterns = [path("settings/", AdminSettingsView.as_view()), *router.urls]
