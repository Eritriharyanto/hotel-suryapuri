from ..models import AuditLog


def record(actor, action, target_type, target_id, **metadata):
    return AuditLog.objects.create(
        actor=actor, actor_role=getattr(actor, "role", ""), action=action,
        target_type=target_type, target_id=str(target_id), metadata=metadata,
    )
