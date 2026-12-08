from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("room-types", views.AdminRoomTypeViewSet, basename="admin-room-types")
router.register("facilities", views.AdminFacilityViewSet, basename="admin-facilities")
router.register("rooms", views.AdminRoomViewSet, basename="admin-rooms")
router.register("room-blocks", views.AdminRoomBlockViewSet, basename="admin-room-blocks")
urlpatterns = router.urls
