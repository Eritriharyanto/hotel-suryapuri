from rest_framework.routers import SimpleRouter

from .admin_views import AdminPromotionViewSet

router = SimpleRouter()
router.register("promotions", AdminPromotionViewSet, basename="admin-promotions")
urlpatterns = router.urls
