from rest_framework import mixins, serializers, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.operations.models import AuditLog

from . import services


class ReportQuerySerializer(serializers.Serializer):
    range = serializers.ChoiceField(choices=["today", "week", "month", "custom"], required=False, default="month")
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)


class ReportView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        q = ReportQuerySerializer(data=request.query_params)
        q.is_valid(raise_exception=True)
        try:
            start, end = services.resolve_range(q.validated_data["range"], q.validated_data.get("start"), q.validated_data.get("end"))
        except services.ReportRangeError as exc:
            raise ValidationError({"range": [str(exc)]}) from exc
        return Response(services.build_report(start, end))


class DashboardView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response(services.build_dashboard())


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "actor_email", "actor_role", "action", "target_type", "target_id", "metadata", "created_at"]


class AuditLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("actor").order_by("-created_at", "-id")
    filterset_fields = ["action", "actor_role", "target_type"]
    search_fields = ["action", "target_id", "actor__email"]
