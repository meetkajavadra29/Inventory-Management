
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from core.permissions import get_user_business
from .models import Notification
from datetime import timedelta
from django.utils import timezone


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
