from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import CheckInView, CheckOutView, DashboardView, StaffReservationViewSet, StaffRoomViewSet

router = SimpleRouter()
router.register("reservations", StaffReservationViewSet, basename="staff-reservations")
router.register("rooms", StaffRoomViewSet, basename="staff-rooms")

urlpatterns = [
    path("dashboard/", DashboardView.as_view()),
    path("check-in/", CheckInView.as_view()),
    path("check-out/", CheckOutView.as_view()),
    *router.urls,
]
