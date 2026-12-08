from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import AuditLogViewSet, DashboardView, ReportView

router = SimpleRouter()
router.register("audit-logs", AuditLogViewSet, basename="admin-audit-logs")
urlpatterns = [path("dashboard/", DashboardView.as_view()), path("reports/", ReportView.as_view()), *router.urls]
