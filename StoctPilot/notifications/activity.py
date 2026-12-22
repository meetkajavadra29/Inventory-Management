
from notifications.models import AuditLog


def log_activity(
    business,
    user,
    action,
    table_name,
    record_id=None,
    description="",
):
    """
    Create an activity log for a business operation.
    """

    return AuditLog.objects.create(
        business=business,
        user=user,
        action=action,
        table_name=table_name,
        record_id=record_id,
        description=description,
    )
