from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole

from .models import CancellationPolicy, HotelSettings
from .serializers import CancellationPolicySerializer, HotelSettingsSerializer


class AdminSettingsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response(HotelSettingsSerializer(HotelSettings.get()).data)

    def patch(self, request):
        s = HotelSettingsSerializer(HotelSettings.get(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)


class AdminCancellationPolicyViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = CancellationPolicySerializer
    queryset = CancellationPolicy.objects.prefetch_related("rules").order_by("id")
    http_method_names = ["get", "post", "patch", "head", "options"]
    # Perubahan policy hanya berlaku untuk reservasi BARU (reservasi lama memakai policy_snapshot).
