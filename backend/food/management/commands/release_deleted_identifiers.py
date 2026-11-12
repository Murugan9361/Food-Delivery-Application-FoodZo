from django.core.management.base import BaseCommand
from food.identifier_service import (
    release_expired_deleted_users,
    get_identifier_retention_days
)


class Command(BaseCommand):
    help = "Anonymizes soft-deleted users whose identifier retention period has ended."

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Report accounts eligible for release without modifying database.',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        retention_days = get_identifier_retention_days()

        self.stdout.write(f"Checking for deleted users with expired retention (retention_days={retention_days})...")
        if dry_run:
            from datetime import timedelta
            from django.utils import timezone
            from food.models import UserProfile
            now = timezone.now()
            cutoff = now - timedelta(days=retention_days) if retention_days > 0 else now
            candidates = UserProfile.objects.filter(
                is_deleted=True,
                deleted_at__lte=cutoff
            ).exclude(user__username__startswith='deleted_')
            self.stdout.write(self.style.SUCCESS(f"[DRY RUN] {candidates.count()} user(s) eligible for identifier release."))
            for p in candidates:
                self.stdout.write(f"  - User #{p.user_id} ({p.user.username}, deleted on {p.deleted_at})")
            return

        count = release_expired_deleted_users()
        self.stdout.write(self.style.SUCCESS(f"Successfully released identifiers for {count} expired deleted user(s)."))
