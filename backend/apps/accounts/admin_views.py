from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Role, User
from .permissions import IsAdminRole
from .serializers import AdminUserSerializer, ReceptionistCreateSerializer
from .services import auth as auth_service
from .services.sessions import revoke_all_sessions


class AdminUserViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Kelola customer & receptionist. Role tidak dapat diubah lewat API; tidak ada hard delete."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminUserSerializer
    queryset = User.objects.all().order_by("-created_at")
    filterset_fields = ["role", "is_active"]
    search_fields = ["name", "email", "phone"]
    ordering_fields = ["created_at", "name", "email"]
    http_method_names = ["get", "patch", "head", "options"]

    def perform_update(self, serializer):
        user = serializer.save()
        if not user.is_active:
            revoke_all_sessions(user)


class ReceptionistCreateView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        s = ReceptionistCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = User.objects.create_user(role=Role.RECEPTIONIST, password=None, **s.validated_data)
        # Tanpa password awal: receptionist menetapkan sendiri lewat tautan reset.
        auth_service.request_password_reset(email=user.email)
        return Response(AdminUserSerializer(user).data, status=status.HTTP_201_CREATED)
