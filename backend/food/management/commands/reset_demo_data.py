import os
import shutil
from decimal import Decimal
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem, ItemVariant,
    AddonGroup, Addon, Coupon, CouponUsage, Address, Review, Order, OrderItem,
    OrderEvent, DeliveryOffer, Wallet, WalletTransaction, Notification, SupportTicket,
    RiderProfile, CustomerProfile, AdminAlert, Payout, RiderLocationHistory
)
from food.seed.seeder import seed_demo_system


class Command(BaseCommand):
    help = 'Reset database to the canonical FOUR-ROLE demo state with 4 restaurants, 3 riders, 1 customer'

    def add_arguments(self, parser):
        parser.add_argument(
            '--yes',
            action='store_true',
            help='Confirmation flag to proceed with database reset'
        )

    def handle(self, *args, **options):
        # 1. Verification of confirmation and DEBUG
        if not options.get('yes'):
            raise CommandError("Refusing to reset data: --yes confirmation flag is required.")

        if not getattr(settings, 'DEBUG', False):
            raise CommandError("Refusing to reset data: DEBUG must be True.")

        # 2. Database backup
        db_path = settings.DATABASES['default'].get('NAME')
        backup_created = None
        if db_path and db_path != ':memory:' and os.path.exists(str(db_path)):
            timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
            backup_path = str(db_path).replace('.sqlite3', f'.backup.{timestamp}.sqlite3')
            shutil.copy2(str(db_path), backup_path)
            backup_created = backup_path
            self.stdout.write(self.style.SUCCESS(f"Snapshot created: {backup_path}"))

        # 3. Purge dynamic and product data
        counts = {
            'order_events': OrderEvent.objects.all().delete()[0],
            'order_items': OrderItem.objects.all().delete()[0],
            'orders': Order.objects.all().delete()[0],
            'delivery_offers': DeliveryOffer.objects.all().delete()[0],
            'notifications': Notification.objects.all().delete()[0],
            'reviews': Review.objects.all().delete()[0],
            'coupon_usages': CouponUsage.objects.all().delete()[0],
            'coupons': Coupon.objects.all().delete()[0],
            'wallet_tx': WalletTransaction.objects.all().delete()[0],
            'rider_history': RiderLocationHistory.objects.all().delete()[0],
            'alerts': AdminAlert.objects.all().delete()[0],
            'payouts': Payout.objects.all().delete()[0],
            'support_tickets': SupportTicket.objects.all().delete()[0],
            'addons': Addon.objects.all().delete()[0],
            'addon_groups': AddonGroup.objects.all().delete()[0],
            'variants': ItemVariant.objects.all().delete()[0],
            'menu_items': MenuItem.objects.all().delete()[0],
            'categories': MenuCategory.objects.all().delete()[0],
        }

        # 4. Prune extra users (keep only canonical 4 roles accounts)
        canonical_usernames = [
            'superadmin',
            'owner1', 'owner2', 'owner3', 'owner4',
            'rider1', 'rider2', 'rider3',
            'demo'
        ]
        extra_users_deleted = User.objects.exclude(username__in=canonical_usernames).delete()[0]
        counts['extra_users'] = extra_users_deleted

        # 5. Delete any non-canonical restaurants
        Restaurant.objects.exclude(
            name__in=['Spice Garden', 'Biryani Junction', 'Pizza Corner', 'Wok and Roll']
        ).delete()

        # 6. Execute idempotent canonical seed
        seed_demo_system(stdout=self.stdout, style=self.style)

        # 7. Verification log
        self.stdout.write(self.style.SUCCESS("=== RESET COMPLETE ==="))
        self.stdout.write(f"Remaining Users ({User.objects.count()}): {', '.join(sorted(User.objects.values_list('username', flat=True)))}")
        self.stdout.write(f"Remaining Restaurants ({Restaurant.objects.count()}): {', '.join(Restaurant.objects.values_list('name', flat=True))}")
        self.stdout.write(f"Purged records: {counts}")
