from django.core.management.base import BaseCommand
from django.utils import timezone
from food.models import EmailLog
from food.email_service import _deliver_email_log


class Command(BaseCommand):
    help = 'Process and dispatch queued or retriable failed email logs'

    def add_arguments(self, parser):
        parser.add_arguments_to_base = False
        parser.add_argument('--max-retries', type=int, default=3, help='Max retry attempts for failed emails')
        parser.add_argument('--limit', type=int, default=50, help='Max emails to process in single batch')

    def handle(self, *args, **options):
        max_retries = options.get('max_retries', 3)
        limit = options.get('limit', 50)

        pending = EmailLog.objects.filter(
            status__in=['QUEUED', 'FAILED'],
            attempts__lt=max_retries
        ).order_by('created_at')[:limit]

        count = pending.count()
        if count == 0:
            self.stdout.write(self.style.SUCCESS("No queued or retriable emails found."))
            return

        self.stdout.write(f"Found {count} queued/retriable email(s). Processing...")
        sent = 0
        failed = 0

        for email_log in pending:
            _deliver_email_log(email_log.id)
            email_log.refresh_from_db()
            if email_log.status == 'SENT':
                sent += 1
            else:
                failed += 1

        self.stdout.write(
            self.style.SUCCESS(f"Email queue processing complete. Successfully sent: {sent}, Failed: {failed}")
        )
