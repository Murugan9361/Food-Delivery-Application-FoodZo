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
    OrderEvent, DeliveryOffer, RiderBoard, Wallet, WalletTransaction, Notification, SupportTicket,
    RiderProfile, CustomerProfile, AdminAlert, Payout, RiderLocationHistory, RiderShiftLog,
    RiderOrderStep, RiderEarning, RiderIncentiveProgress, CashDeposit, RiderRating,
    SOSAlert, OrderMessage, EmailLog, AuditLog, Favorite, Collection,
    DeliveryPin, AddressIssue
)
from food.seed.seeder import seed_demo_system


class Command(BaseCommand):
    help = 'Reset database to minimal clean demo state with 1 restaurant, 1 rider, 1 customer, 1 superadmin'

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

        # Helper to safely delete querysets (handling soft-delete and tuples)
        def purge(model):
            try:
                # Use all_objects if model has soft-delete manager, to hard-delete everything
                mgr = getattr(model, 'all_objects', model.objects)
                res = mgr.all().delete()
                return res[0] if isinstance(res, tuple) else res
            except Exception as e:
                return 0

        # 3. Purge dynamic and product data
        counts = {
            'order_events': purge(OrderEvent),
            'order_items': purge(OrderItem),
            'rider_boards': purge(RiderBoard),
            'rider_earnings': purge(RiderEarning),
            'orders': purge(Order),
            'delivery_offers': purge(DeliveryOffer),
            'delivery_pins': purge(DeliveryPin),
            'address_issues': purge(AddressIssue),
            'notifications': purge(Notification),
            'reviews': purge(Review),
            'coupon_usages': purge(CouponUsage),
            'coupons': purge(Coupon),
            'wallet_tx': purge(WalletTransaction),
            'rider_history': purge(RiderLocationHistory),
            'rider_shifts': purge(RiderShiftLog),
            'rider_steps': purge(RiderOrderStep),
            'rider_incentives': purge(RiderIncentiveProgress),
            'cash_deposits': purge(CashDeposit),
            'payouts': purge(Payout),
            'rider_ratings': purge(RiderRating),
            'sos_alerts': purge(SOSAlert),
            'order_messages': purge(OrderMessage),
            'alerts': purge(AdminAlert),
            'support_tickets': purge(SupportTicket),
            'email_logs': purge(EmailLog),
            'addons': purge(Addon),
            'addon_groups': purge(AddonGroup),
            'variants': purge(ItemVariant),
            'menu_items': purge(MenuItem),
            'categories': purge(MenuCategory),
            'favorites': purge(Favorite),
            'collections': purge(Collection),
            'addresses': purge(Address),
            'rider_profiles': purge(RiderProfile),
            'customer_profiles': purge(CustomerProfile),
            'restaurants': purge(Restaurant),
        }

        # Clear past audit logs and preserve table structure
        purge(AuditLog)

        # 4. Prune extra users (keep only superadmin)
        superadmin, _ = User.objects.get_or_create(
            username='superadmin',
            defaults={'email': 'superadmin@foodzo.com', 'is_staff': True, 'is_superuser': True}
        )
        superadmin.set_password('admin1234')
        superadmin.is_staff = True
        superadmin.is_superuser = True
        superadmin.is_active = True
        superadmin.save()
        UserProfile.objects.update_or_create(
            user=superadmin,
            defaults={
                'role': 'SUPER_ADMIN',
                'full_name': 'Chief Super Administrator',
                'phone': '9999999990',
                'is_email_verified': True,
                'email_otp_hash': '',
                'email_otp_expires_at': None,
                'email_otp_attempts': 0,
                'must_change_password': False
            }
        )

        extra_users_deleted = User.objects.exclude(username='superadmin').delete()[0]
        counts['extra_users'] = extra_users_deleted

        # Record one AuditLog row for the reset itself
        AuditLog.objects.create(
            actor=superadmin,
            action="reset_demo_data",
            target_type="System",
            target_id="database",
            reason="Safe reset to minimal canonical state with 1 restaurant, 1 rider, 1 customer, 1 superadmin",
            before={},
            after={'purged_counts': counts}
        )

        # 5. Execute minimal canonical seed
        seed_demo_system(stdout=self.stdout, style=self.style)

        # 6. Final verification table
        remaining_users = list(User.objects.values('id', 'username', 'email', 'profile__role', 'profile__is_email_verified'))
        remaining_restos = list(Restaurant.objects.values('id', 'name', 'cuisine', 'lat', 'lng', 'is_approved', 'is_accepting_orders'))

        self.stdout.write(self.style.SUCCESS("\n=== SAFE RESET COMPLETE ==="))
        self.stdout.write(f"Snapshot created: {backup_created or 'None (in-memory or test)'}")
        self.stdout.write(f"Remaining Users ({len(remaining_users)}):")
        for u in remaining_users:
            self.stdout.write(f"  • {u['username']} | Role: {u['profile__role']} | Email: {u['email']} | Verified: {u['profile__is_email_verified']}")
        self.stdout.write(f"\nRemaining Restaurants ({len(remaining_restos)}):")
        for r in remaining_restos:
            self.stdout.write(f"  • {r['name']} | Cuisine: {r['cuisine']} | Lat/Lng: ({r['lat']}, {r['lng']}) | Approved: {r['is_approved']} | Open: {r['is_accepting_orders']}")
        self.stdout.write(f"\nPurged records: {counts}\n")
