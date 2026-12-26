from django.urls import path
from . import views

urlpatterns = [
    path("", views.notification_list, name="notification_list"),

    path(
        "<int:notification_id>/read/",
        views.notification_mark_read,
        name="notification_mark_read",
    ),
    path(
        "mark-all-read/",
        views.notification_mark_all_read,
        name="notification_mark_all_read",
    ),
    path(
        "<int:notification_id>/delete/",
        views.notification_delete,
        name="notification_delete",
    ),

    # Audit Logs
    path(
        "audit/",
        views.audit_log_list,
        name="audit_log_list",
    ),
    path(
        "audit/<int:audit_id>/",
        views.audit_log_detail,
        name="audit_log_detail",
    ),
]
