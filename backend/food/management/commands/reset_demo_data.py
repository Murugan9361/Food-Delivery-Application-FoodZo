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


class Command(BaseCommand):
    help = 'Reset database to the canonical FOUR-ROLE demo state with zero test orders/products'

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

        # 4. Prune extra users (keep only superadmin, owner1, rider1, demo)
        canonical_usernames = ['superadmin', 'owner1', 'rider1', 'demo']
        extra_users_deleted = User.objects.exclude(username__in=canonical_usernames).delete()[0]
        counts['extra_users'] = extra_users_deleted

        # 5. Seed / reset exactly the four canonical users
        # 5a. Super Admin
        superadmin, _ = User.objects.get_or_create(
            username='superadmin',
            defaults={'email': 'superadmin@foodzo.com', 'is_staff': True, 'is_superuser': True}
        )
        superadmin.set_password('admin1234')
        superadmin.is_staff = True
        superadmin.is_superuser = True
        superadmin.save()
        UserProfile.objects.update_or_create(
            user=superadmin,
            defaults={'role': 'SUPER_ADMIN', 'full_name': 'Super Administrator', 'phone': '9999999990'}
        )
        Wallet.objects.get_or_create(user=superadmin)

        # 5b. Owner 1
        owner1, _ = User.objects.get_or_create(
            username='owner1',
            defaults={'email': 'owner1@foodzo.com'}
        )
        owner1.set_password('owner1234')
        owner1.save()
        UserProfile.objects.update_or_create(
            user=owner1,
            defaults={'role': 'RESTAURANT_OWNER', 'full_name': 'Annamalai Chettiar', 'phone': '9876543220'}
        )
        Wallet.objects.get_or_create(user=owner1)

        # 5c. Rider 1
        rider1, _ = User.objects.get_or_create(
            username='rider1',
            defaults={'email': 'rider1@foodzo.com'}
        )
        rider1.set_password('rider1234')
        rider1.save()
        UserProfile.objects.update_or_create(
            user=rider1,
            defaults={
                'role': 'RIDER',
                'full_name': 'Senthil Kumar (Rider 1)',
                'phone': '9876543211',
                'is_online': True,
                'current_lat': Decimal('13.0425'),
                'current_lng': Decimal('80.2350'),
                'last_location_time': timezone.now()
            }
        )
        RiderProfile.objects.update_or_create(
            user=rider1,
            defaults={
                'approval_status': 'APPROVED',
                'vehicle_type': 'Bike',
                'vehicle_number': 'TN-09-CD-1111',
                'status_reason': ''
            }
        )
        Wallet.objects.get_or_create(user=rider1)

        # 5d. Demo Customer
        demo, _ = User.objects.get_or_create(
            username='demo',
            defaults={'email': 'demo@foodzo.com'}
        )
        demo.set_password('demo1234')
        demo.save()
        UserProfile.objects.update_or_create(
            user=demo,
            defaults={'role': 'CUSTOMER', 'full_name': 'Karthik Raja', 'phone': '9876543210'}
        )
        CustomerProfile.objects.update_or_create(user=demo, defaults={'is_blocked': False, 'blocked_reason': ''})
        demo_wallet, _ = Wallet.objects.get_or_create(user=demo)
        demo_wallet.balance = Decimal('200.00')
        demo_wallet.save(update_fields=['balance'])

        Address.objects.update_or_create(
            user=demo,
            label='Home',
            defaults={
                'address_line': 'Flat 302, Green Meadows, 4th Main Road, T. Nagar, Chennai',
                'landmark': 'Opposite Panagal Park',
                'lat': Decimal('13.0410'),
                'lng': Decimal('80.2330'),
                'is_default': True,
            }
        )

        # 6. Keep ONLY 1 Approved Restaurant owned by owner1
        Restaurant.objects.exclude(owner=owner1).delete()

        default_hours = [
            {'day': d, 'is_closed': False, 'open': '09:00', 'close': '22:00'}
            for d in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        ]

        restaurant, r_created = Restaurant.objects.update_or_create(
            owner=owner1,
            defaults={
                'name': 'Anjappar Chettinad Restaurant',
                'cuisine': 'Chettinad',
                'cuisines': 'Chettinad, South Indian, Biryani',
                'address': '7, Usman Road, T. Nagar, Chennai',
                'lat': Decimal('13.0405'),
                'lng': Decimal('80.2335'),
                'avg_rating': Decimal('4.8'),
                'rating_count': 120,
                'delivery_time_min': 25,
                'price_for_two': 500,
                'is_pure_veg': False,
                'is_approved': True,
                'approval_status': 'APPROVED',
                'is_open': True,
                'is_accepting_orders': True,
                'prep_time_min': 20,
                'delivery_radius_km': Decimal('8.0'),
                'commission_percent': Decimal('15.0'),
                'opening_hours': default_hours,
                'image_url': 'https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1544025162-d76694265947?w=1200&auto=format&fit=crop&q=80',
            }
        )

        # 7. Summary
        remaining_users = list(User.objects.values_list('username', flat=True))
        remaining_restaurants = list(Restaurant.objects.values_list('name', flat=True))
        self.stdout.write(self.style.SUCCESS("=== RESET COMPLETE ==="))
        self.stdout.write(f"Remaining Users ({len(remaining_users)}): {', '.join(remaining_users)}")
        self.stdout.write(f"Remaining Restaurants ({len(remaining_restaurants)}): {', '.join(remaining_restaurants)}")
        self.stdout.write(f"Rider1 location: ({rider1.profile.current_lat}, {rider1.profile.current_lng}), status: APPROVED, online: {rider1.profile.is_online}")
        self.stdout.write(f"Demo wallet balance: ₹{demo_wallet.balance}")
        self.stdout.write(f"Purged records: {counts}")
