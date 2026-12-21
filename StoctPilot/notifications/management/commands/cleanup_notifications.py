
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from notifications.models import Notification


class Command(BaseCommand):
    help = "Delete notifications older than 30 days."

    def handle(self, *args, **options):
        cutoff_date = timezone.now() - timedelta(days=30)

        deleted_count, _ = Notification.objects.filter(
            created_at__lt=cutoff_date
        ).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully deleted {deleted_count} old notification records."
            )
        )
