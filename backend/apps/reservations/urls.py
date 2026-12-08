from rest_framework.routers import SimpleRouter

from .views import ReservationViewSet

router = SimpleRouter()
router.register("reservations", ReservationViewSet, basename="reservations")
urlpatterns = router.urls
