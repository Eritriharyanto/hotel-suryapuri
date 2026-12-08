from rest_framework.routers import SimpleRouter

from .views import PublicGalleryViewSet

router = SimpleRouter()
router.register("", PublicGalleryViewSet, basename="gallery")
urlpatterns = router.urls
