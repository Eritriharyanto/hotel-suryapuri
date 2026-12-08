from rest_framework.routers import SimpleRouter

from .views import MyReviewViewSet, PublicReviewViewSet

router = SimpleRouter()
router.register("mine", MyReviewViewSet, basename="my-reviews")
router.register("", PublicReviewViewSet, basename="reviews")
urlpatterns = router.urls
