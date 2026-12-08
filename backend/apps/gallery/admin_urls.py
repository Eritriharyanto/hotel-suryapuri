from rest_framework.routers import SimpleRouter

from .views import AdminGalleryViewSet, AdminRoomImageViewSet

router = SimpleRouter()
router.register("gallery", AdminGalleryViewSet, basename="admin-gallery")
router.register("room-images", AdminRoomImageViewSet, basename="admin-room-images")
urlpatterns = router.urls
