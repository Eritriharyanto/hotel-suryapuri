from rest_framework.routers import SimpleRouter

from .admin_views import AdminPaymentViewSet, AdminRefundViewSet

router = SimpleRouter()
router.register("payments", AdminPaymentViewSet, basename="admin-payments")
router.register("refunds", AdminRefundViewSet, basename="admin-refunds")
urlpatterns = router.urls
