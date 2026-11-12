from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from food.models import DeliveryPin


class Command(BaseCommand):
    help = "Cleanup rider-created delivery pins 24 hours after delivery, preserving verified address pins."

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(hours=24)
        # Pins for orders delivered more than 24 hours ago
        stale_pins = DeliveryPin.objects.filter(
            order__status='DELIVERED',
            order__delivered_at__lt=cutoff
        )
        count = stale_pins.count()
        stale_pins.delete()
        self.stdout.write(self.style.SUCCESS(f"Cleaned up {count} delivery pin(s) older than 24 hours post-delivery."))
