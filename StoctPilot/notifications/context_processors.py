from .models import Notification


def unread_notification_count(request):
    if not request.user.is_authenticated:
        return {
            "unread_notification_count": 0
        }

    if not request.user.business_id:
        return {
            "unread_notification_count": 0
        }

    count = Notification.objects.filter(
        business_id=request.user.business_id,
        user=request.user,
        is_read=False,
    ).count()

    return {
        "unread_notification_count": count
    }