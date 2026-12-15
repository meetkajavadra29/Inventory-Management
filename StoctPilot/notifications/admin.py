
from django.contrib import admin
from .models import Notification, AuditLog


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'business',
        'user',
        'title',
        'notification_type',
        'is_read',
        'created_at',
    )

    search_fields = (
        'title',
        'message',
        'user__username',
    )

    list_filter = (
        'notification_type',
        'is_read',
        'created_at',
    )


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'business',
        'user',
        'action',
        'table_name',
        'record_id',
        'created_at',
    )

    search_fields = (
        'action',
        'table_name',
        'description',
    )

    list_filter = (
        'action',
        'created_at',
    )

    readonly_fields = (
        'business',
        'user',
        'action',
        'table_name',
        'record_id',
        'description',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
