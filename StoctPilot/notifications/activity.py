
from notifications.models import AuditLog


def log_activity(
    business,
    user,
    action,
    table_name,
    record_id=None,
    description="",
    old_values=None,
    new_values=None,
    object_repr="",
):
    """
    Centralized activity logging for StockPilot.

    Existing calls remain compatible.
    New calls can also record previous and updated values.
    """

    return AuditLog.objects.create(
        business=business,
        user=user,
        action=action,
        table_name=table_name,
        record_id=record_id,
        description=description,
        old_values=old_values or {},
        new_values=new_values or {},
        object_repr=str(object_repr)[:255],
    )
