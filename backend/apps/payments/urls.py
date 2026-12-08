from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import PaymentCreateView, PaymentViewSet, WebhookView

router = SimpleRouter()
router.register("", PaymentViewSet, basename="payments")

urlpatterns = [
    path("create/", PaymentCreateView.as_view()),
    path("webhook/", WebhookView.as_view()),
    *router.urls,
]
