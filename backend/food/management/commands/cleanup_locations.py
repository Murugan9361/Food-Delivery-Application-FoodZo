from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from food.models import RiderLocationHistory


class Command(BaseCommand):
    help = 'Clean up rider location history points older than 24 hours'

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=24, help='Retention period in hours (default: 24)')

    def handle(self, *args, **options):
        hours = options['hours']
        cutoff = timezone.now() - timedelta(hours=hours)
        deleted_count, _ = RiderLocationHistory.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(self.style.SUCCESS(f"Cleaned up {deleted_count} location history points older than {hours} hours."))
