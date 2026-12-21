from django.db.models.signals import post_save
from django.dispatch import receiver

from inventory.models import Stock
from .services import check_low_stock


@receiver(post_save, sender=Stock)
def stock_low_stock_notification(sender, instance, created, **kwargs):
    check_low_stock(instance)