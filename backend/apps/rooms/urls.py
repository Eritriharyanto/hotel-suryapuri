from rest_framework.routers import SimpleRouter

from .views import PublicRoomTypeViewSet

router = SimpleRouter()
router.register("", PublicRoomTypeViewSet, basename="rooms")
urlpatterns = router.urls
