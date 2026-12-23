
from django.conf import settings
from django.db import models


class Notification(models.Model):

    class NotificationType(models.TextChoices):
        LOW_STOCK = "LOW_STOCK", "Low Stock"
        PURCHASE = "PURCHASE", "Purchase"
        SALE = "SALE", "Sale"
        GENERAL = "GENERAL", "General"

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    title = models.CharField(max_length=150)
    message = models.TextField()

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.GENERAL,
    )

    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class AuditLog(models.Model):

    class Action(models.TextChoices):
        CREATE = "CREATE", "Created"
        UPDATE = "UPDATE", "Updated"
        DELETE = "DELETE", "Deleted"
        ACTIVATE = "ACTIVATE", "Activated"
        DEACTIVATE = "DEACTIVATE", "Deactivated"
        CONFIRM = "CONFIRM", "Confirmed"
        COMPLETE = "COMPLETE", "Completed"
        CANCEL = "CANCEL", "Cancelled"
        APPROVE = "APPROVE", "Approved"
        REJECT = "REJECT", "Rejected"
        RECEIVE = "RECEIVE", "Received"
        TRANSFER = "TRANSFER", "Transferred"
        OTHER = "OTHER", "Other"

    business = models.ForeignKey(
        "businesses.Business",
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )

    action = models.CharField(max_length=100)

    table_name = models.CharField(max_length=100)

    record_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    description = models.TextField(blank=True)

    # Previous and updated record information.
    old_values = models.JSONField(
        default=dict,
        blank=True,
    )

    new_values = models.JSONField(
        default=dict,
        blank=True,
    )

    # Human-readable record identification.
    object_repr = models.CharField(
        max_length=255,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["business", "-created_at"],
                name="notif_audit_biz_date_idx",
            ),
            models.Index(
                fields=["table_name", "-created_at"],
                name="notif_audit_table_date_idx",
            ),
        ]

    def __str__(self):
        return f"{self.action} - {self.table_name}"
