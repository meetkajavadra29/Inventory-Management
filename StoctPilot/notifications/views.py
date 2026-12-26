from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import CharField, Q
from django.db.models.functions import Cast
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from core.permissions import get_user_business
from .models import AuditLog, Notification


@login_required
def notification_list(request):
    business = get_user_business(request.user)

    # Delete notifications older than 30 days
    cutoff_date = timezone.now() - timedelta(days=30)

    Notification.objects.filter(
        business=business,
        user=request.user,
        created_at__lt=cutoff_date,
    ).delete()

    # Get remaining notifications
    notifications = Notification.objects.filter(
        business=business,
        user=request.user,
    )

    context = {
        "notifications": notifications,
        "total_notifications": notifications.count(),
        "unread_notifications": notifications.filter(
            is_read=False
        ).count(),
    }

    return render(
        request,
        "notifications/notification_list.html",
        context,
    )


@login_required
@require_POST
def notification_mark_read(request, notification_id):
    business = get_user_business(request.user)

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        business=business,
        user=request.user,
    )

    notification.is_read = True
    notification.save(update_fields=["is_read"])

    messages.success(request, "Notification marked as read.")

    return redirect("notification_list")


@login_required
@require_POST
def notification_mark_all_read(request):
    business = get_user_business(request.user)

    Notification.objects.filter(
        business=business,
        user=request.user,
        is_read=False,
    ).update(is_read=True)

    messages.success(request, "All notifications marked as read.")

    return redirect("notification_list")


@login_required
@require_POST
def notification_delete(request, notification_id):
    business = get_user_business(request.user)

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        business=business,
        user=request.user,
    )

    notification.delete()

    messages.success(request, "Notification deleted successfully.")

    return redirect("notification_list")


def get_accessible_audit_logs(user):
    """
    Return audit logs the current user is permitted to view.
    """
    business = get_user_business(user)

    logs = AuditLog.objects.filter(
        business=business
    ).select_related("user", "business")

    if user.role == "ADMIN":
        return logs

    if user.role == "MANAGER":
        return logs.filter(
            Q(user=user) | Q(user__manager=user)
        )

    raise PermissionDenied(
        "You do not have permission to view audit logs."
    )


@login_required
def audit_log_list(request):
    logs = get_accessible_audit_logs(request.user)

    search = request.GET.get("search", "").strip()
    action = request.GET.get("action", "").strip()
    table_name = request.GET.get("table", "").strip()
    user_id = request.GET.get("user", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()

    if search:
        logs = logs.annotate(
            record_id_text=Cast(
                "record_id",
                output_field=CharField(),
            )
        ).filter(
            Q(description__icontains=search)
            | Q(object_repr__icontains=search)
            | Q(table_name__icontains=search)
            | Q(action__icontains=search)
            | Q(record_id_text__icontains=search)
        )

    if action:
        logs = logs.filter(action=action)

    if table_name:
        logs = logs.filter(table_name=table_name)

    if user_id.isdigit():
        logs = logs.filter(user_id=int(user_id))

    if date_from:
        parsed_date = parse_date(date_from)
        if parsed_date:
            logs = logs.filter(created_at__date__gte=parsed_date)

    if date_to:
        parsed_date = parse_date(date_to)
        if parsed_date:
            logs = logs.filter(created_at__date__lte=parsed_date)

    # Build filter options from accessible records only.
    available_logs = get_accessible_audit_logs(request.user)

    actions = (
        available_logs.order_by()
        .values_list("action", flat=True)
        .distinct()
        .order_by("action")
    )

    tables = (
        available_logs.order_by()
        .values_list("table_name", flat=True)
        .distinct()
        .order_by("table_name")
    )

    users = (
        available_logs.filter(user__isnull=False)
        .order_by()
        .values("user_id", "user__username")
        .distinct()
        .order_by("user__username")
    )

    paginator = Paginator(logs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "audit_logs": page_obj.object_list,
        "actions": actions,
        "tables": tables,
        "users": users,
        "search": search,
        "selected_action": action,
        "selected_table": table_name,
        "selected_user": user_id,
        "date_from": date_from,
        "date_to": date_to,
    }

    return render(
        request,
        "notifications/audit_log_list.html",
        context,
    )


@login_required
def audit_log_detail(request, audit_id):
    audit_log = get_object_or_404(
        get_accessible_audit_logs(request.user),
        pk=audit_id,
    )

    return render(
        request,
        "notifications/audit_log_detail.html",
        {"audit_log": audit_log},
    )
