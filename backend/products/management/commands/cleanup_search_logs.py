from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from products.models import SearchQueryLog


class Command(BaseCommand):
    help = "Delete search query logs older than the configured number of days."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=30,
            help="Keep search query logs for this many days. Default: 30.",
        )

    def handle(self, *args, **options):
        days = options["days"]
        if days < 1:
            raise ValueError("--days must be greater than 0")

        cutoff = timezone.now() - timedelta(days=days)
        deleted_count, deleted_by_model = SearchQueryLog.objects.filter(
            created_at__lt=cutoff
        ).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Deleted {deleted_count} search log records older than {days} days."
            )
        )
