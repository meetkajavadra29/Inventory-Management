from django.contrib.auth import get_user_model

from .models import Notification


User = get_user_model()


def check_low_stock(stock):
    product = stock.product
    warehouse = stock.warehouse

    minimum_stock = product.minimum_stock

    stock_record_key = f"Stock record ID: {stock.pk}"

    existing_notifications = Notification.objects.filter(
        business_id=warehouse.business_id,
        notification_type=Notification.NotificationType.LOW_STOCK,
        message__contains=stock_record_key,
    )

    # Stock recovered: close previous unread alerts.
    if stock.quantity > minimum_stock:
        existing_notifications.filter(
            is_read=False
        ).update(is_read=True)

        return

    if stock.quantity == 0:
        alert_status = "OUT OF STOCK"
    else:
        alert_status = "LOW STOCK"

    item_name = product.name

    if stock.variant:
        item_name = f"{item_name} - {stock.variant.name}"

    title = f"Stock Alert: {item_name}"

    message = (
        f"{alert_status}: {item_name} in {warehouse.name}. "
        f"Available quantity: {stock.quantity}. "
        f"Minimum stock level: {minimum_stock}. "
        f"{stock_record_key}"
    )

    recipients = User.objects.filter(
        business_id=warehouse.business_id,
        role__in=[
            User.Role.ADMIN,
            User.Role.MANAGER,
        ],
        is_active=True,
    )

    for user in recipients:
        notification = existing_notifications.filter(
            user=user,
            is_read=False,
        ).first()

        if notification:
            notification.title = title
            notification.message = message
            notification.save(
                update_fields=["title", "message"]
            )
        else:
            Notification.objects.create(
                business_id=warehouse.business_id,
                user=user,
                title=title,
                message=message,
                notification_type=Notification.NotificationType.LOW_STOCK,
            )