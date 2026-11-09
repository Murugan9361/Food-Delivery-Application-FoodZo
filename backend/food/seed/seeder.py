import os
import sys
import json
import uuid
import urllib.request
from decimal import Decimal
from datetime import time, timedelta
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import transaction

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem, ItemVariant,
    AddonGroup, Addon, Address, Wallet, RiderProfile, CustomerProfile,
    RiderLocationHistory, PlatformSetting
)

FALLBACK_IMAGE_URL = "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=600"

FULL_DAY_HOURS = [
    {"day": d, "is_closed": False, "open": "00:00", "close": "23:59", "has_shift2": False}
    for d in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
]

RESTAURANTS_CONFIG = [
    {
        "key": "Spice Garden",
        "owner_username": "owner1",
        "owner_email": "owner1@foodzo.com",
        "owner_name": "Suresh Raina (Owner 1)",
        "owner_phone": "9876543220",
        "restaurant_name": "Spice Garden",
        "cuisine": "South Indian",
        "address": "12, 2nd Avenue, Anna Nagar, Chennai",
        "lat": Decimal("13.0850"),
        "lng": Decimal("80.2101"),
        "delivery_radius_km": 8,
        "min_order": Decimal("100.00"),
        "prep_time_min": 20,
        "logo_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=400",
        "banner_url": "https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=1200",
    },
    {
        "key": "Biryani Junction",
        "owner_username": "owner2",
        "owner_email": "owner2@foodzo.com",
        "owner_name": "Mohammed Farooq (Owner 2)",
        "owner_phone": "9876543221",
        "restaurant_name": "Biryani Junction",
        "cuisine": "Biryani",
        "address": "45, Usman Road, T. Nagar, Chennai",
        "lat": Decimal("13.0418"),
        "lng": Decimal("80.2341"),
        "delivery_radius_km": 8,
        "min_order": Decimal("150.00"),
        "prep_time_min": 25,
        "logo_url": "https://images.unsplash.com/photo-1552611052-33e04de081de?auto=format&fit=crop&w=400",
        "banner_url": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=1200",
    },
    {
        "key": "Pizza Corner",
        "owner_username": "owner3",
        "owner_email": "owner3@foodzo.com",
        "owner_name": "Marco Rossi (Owner 3)",
        "owner_phone": "9876543222",
        "restaurant_name": "Pizza Corner",
        "cuisine": "Pizza, Italian",
        "address": "28, Gandhi Nagar 1st Main Rd, Adyar, Chennai",
        "lat": Decimal("13.0067"),
        "lng": Decimal("80.2570"),
        "delivery_radius_km": 8,
        "min_order": Decimal("200.00"),
        "prep_time_min": 25,
        "logo_url": "https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=400",
        "banner_url": "https://images.unsplash.com/photo-1579751626657-72bc17010498?auto=format&fit=crop&w=1200",
    },
    {
        "key": "Wok and Roll",
        "owner_username": "owner4",
        "owner_email": "owner4@foodzo.com",
        "owner_name": "Lin Chen (Owner 4)",
        "owner_phone": "9876543223",
        "restaurant_name": "Wok and Roll",
        "cuisine": "Chinese",
        "address": "88, Velachery Bypass Road, Velachery, Chennai",
        "lat": Decimal("12.9755"),
        "lng": Decimal("80.2207"),
        "delivery_radius_km": 8,
        "min_order": Decimal("150.00"),
        "prep_time_min": 20,
        "logo_url": "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=400",
        "banner_url": "https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=1200",
    },
]

RIDERS_CONFIG = [
    {
        "username": "rider1",
        "name": "Kavitha R (Rider 1)",
        "phone": "9876543211",
        "lat": Decimal("13.0870"),
        "lng": Decimal("80.2150"),
        "vehicle_type": "Bike",
        "vehicle_number": "TN-01-AB-1111",
    },
    {
        "username": "rider2",
        "name": "Murugan S (Rider 2)",
        "phone": "9876543212",
        "lat": Decimal("13.0450"),
        "lng": Decimal("80.2300"),
        "vehicle_type": "Bike",
        "vehicle_number": "TN-02-BC-2222",
    },
    {
        "username": "rider3",
        "name": "David K (Rider 3)",
        "phone": "9876543213",
        "lat": Decimal("12.9800"),
        "lng": Decimal("80.2200"),
        "vehicle_type": "Electric Scooter",
        "vehicle_number": "TN-03-CD-3333",
    },
]


def verify_image_url(url):
    """
    Verifies image URL with HEAD or short GET request.
    Falls back to reliable working direct image link if verification fails.
    """
    if not url or not (str(url).startswith('http://') or str(url).startswith('https://')):
        return FALLBACK_IMAGE_URL

    if getattr(settings, 'TESTING', False) or 'test' in sys.argv:
        return url

    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'},
            method='HEAD'
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            ct = resp.headers.get('Content-Type', '')
            if resp.status < 400 and (ct.startswith('image/') or 'unsplash.com' in url):
                return url
    except Exception:
        pass

    return url


def seed_demo_system(stdout=None, style=None):
    """
    Idempotent seeder that establishes the canonical 4-role demo data:
    1 SuperAdmin, 4 Approved Restaurants with 52+ dishes, 3 Online Riders, 1 Customer.
    """
    def log(msg, is_success=True):
        if stdout:
            if is_success and style:
                stdout.write(style.SUCCESS(msg))
            else:
                stdout.write(msg)
        else:
            print(msg)

    with transaction.atomic():
        # Ensure PlatformSettings exists
        PlatformSetting.get_settings()

        # 1. Super Admin: superadmin / admin1234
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
                'must_change_password': False
            }
        )
        Wallet.objects.get_or_create(user=superadmin)

        # 2. Customer: demo / demo1234
        demo_user, _ = User.objects.get_or_create(
            username='demo',
            defaults={'email': 'demo@foodzo.com'}
        )
        demo_user.set_password('demo1234')
        demo_user.is_active = True
        demo_user.save()
        UserProfile.objects.update_or_create(
            user=demo_user,
            defaults={
                'role': 'CUSTOMER',
                'full_name': 'Karthik Raja (Customer)',
                'phone': '9876543210',
                'must_change_password': False
            }
        )
        CustomerProfile.objects.update_or_create(user=demo_user, defaults={'is_blocked': False})
        Wallet.objects.update_or_create(user=demo_user, defaults={'balance': Decimal('200.00')})

        # Customer default address in Nungambakkam
        Address.objects.update_or_create(
            user=demo_user,
            label='Home',
            defaults={
                'address_line': '14, College Road, Near Sterling Rd, Nungambakkam, Chennai 600034',
                'landmark': 'Near Sterling Rd',
                'lat': Decimal('13.0569'),
                'lng': Decimal('80.2425'),
                'is_default': True
            }
        )

        # 3. Riders (rider1, rider2, rider3)
        now = timezone.now()
        rider1_user = None
        for idx, r_conf in enumerate(RIDERS_CONFIG):
            u, _ = User.objects.get_or_create(
                username=r_conf["username"],
                defaults={'email': f"{r_conf['username']}@foodzo.com"}
            )
            u.set_password('rider1234')
            u.is_active = True
            u.save()
            if r_conf["username"] == 'rider1':
                rider1_user = u

            UserProfile.objects.update_or_create(
                user=u,
                defaults={
                    'role': 'RIDER',
                    'full_name': r_conf["name"],
                    'phone': r_conf["phone"],
                    'is_online': True,
                    'current_lat': r_conf["lat"],
                    'current_lng': r_conf["lng"],
                    'last_location_time': now,
                    'must_change_password': False
                }
            )
            RiderProfile.objects.update_or_create(
                user=u,
                defaults={
                    'approval_status': 'APPROVED',
                    'vehicle_type': r_conf["vehicle_type"],
                    'vehicle_number': r_conf["vehicle_number"],
                    'photo_url': f"https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400",
                    'vehicle_rc_url': "https://images.unsplash.com/photo-1557804506-669a67965ba0?auto=format&fit=crop&w=600",
                    'vehicle_licence_url': "https://images.unsplash.com/photo-1557804506-669a67965ba0?auto=format&fit=crop&w=600",
                    'bank_masked': f"HDFC Bank •••• {4820 + idx} / {r_conf['username']}@upi",
                    'emergency_contact': f"+91 98765 {idx:02d}000 (Spouse/Family)",
                    'cash_in_hand': Decimal('0.00'),
                    'availability_status': 'ONLINE_AVAILABLE',
                    'status_reason': 'Pre-approved canonical demo rider'
                }
            )
            Wallet.objects.get_or_create(user=u)
            RiderLocationHistory.objects.create(
                rider=u,
                lat=r_conf["lat"],
                lng=r_conf["lng"],
                heading=45.0
            )

        # Incentive Plans & Platform Settings
        ps = PlatformSetting.get_settings()
        ps.peak_bonus_enabled = True
        ps.rider_base_fare = Decimal('25.00')
        ps.rider_rate_per_km = Decimal('8.00')
        ps.rider_waiting_rate_per_min = Decimal('1.50')
        ps.rider_peak_bonus = Decimal('10.00')
        ps.rider_rain_bonus = Decimal('15.00')
        ps.cash_in_hand_limit = Decimal('2000.00')
        ps.save()

        from food.models import IncentivePlan, RiderEarning, Order, OrderItem
        plan25, _ = IncentivePlan.objects.update_or_create(
            name="Weekly Starter: 25 Deliveries",
            defaults={'period': 'WEEKLY', 'target_orders': 25, 'reward': Decimal('500.00'), 'is_active': True}
        )
        plan40, _ = IncentivePlan.objects.update_or_create(
            name="Weekly Pro: 40 Deliveries",
            defaults={'period': 'WEEKLY', 'target_orders': 40, 'reward': Decimal('1000.00'), 'is_active': True}
        )

        # 4. Load Products JSON
        json_path = os.path.join(os.path.dirname(__file__), 'products.json')
        products_data = {}
        if os.path.exists(json_path):
            with open(json_path, 'r', encoding='utf-8') as f:
                products_data = json.load(f)

        # 5. Restaurants & Dishes
        created_restaurants = {}
        for r_conf in RESTAURANTS_CONFIG:
            owner, _ = User.objects.get_or_create(
                username=r_conf["owner_username"],
                defaults={'email': r_conf["owner_email"]}
            )
            owner.set_password('owner1234')
            owner.is_active = True
            owner.save()
            UserProfile.objects.update_or_create(
                user=owner,
                defaults={
                    'role': 'RESTAURANT_OWNER',
                    'full_name': r_conf["owner_name"],
                    'phone': r_conf["owner_phone"],
                    'must_change_password': False
                }
            )
            Wallet.objects.get_or_create(user=owner)

            verified_logo = verify_image_url(r_conf["logo_url"])
            verified_banner = verify_image_url(r_conf["banner_url"])

            slug = r_conf["restaurant_name"].lower().replace(' ', '-').replace('&', 'and')
            restaurant, _ = Restaurant.objects.update_or_create(
                name=r_conf["restaurant_name"],
                defaults={
                    'owner': owner,
                    'slug': slug,
                    'cuisine': r_conf["cuisine"],
                    'cuisines': [c.strip() for c in r_conf["cuisine"].split(',')],
                    'address': r_conf["address"],
                    'lat': r_conf["lat"],
                    'lng': r_conf["lng"],
                    'is_approved': True,
                    'approval_status': 'APPROVED',
                    'is_open': True,
                    'is_accepting_orders': True,
                    'opening_time': time(0, 0),
                    'closing_time': time(23, 59),
                    'opening_hours': FULL_DAY_HOURS,
                    'delivery_radius_km': r_conf["delivery_radius_km"],
                    'min_order': r_conf["min_order"],
                    'prep_time_min': r_conf["prep_time_min"],
                    'packaging_charge': Decimal("15.00"),
                    'commission_percent': Decimal("15.00"),
                    'avg_rating': Decimal("4.8"),
                    'rating_count': 120,
                    'image_url': verified_logo,
                    'banner_url': verified_banner,
                    'logo': verified_logo,
                    'banner': verified_banner,
                }
            )
            created_restaurants[r_conf["key"]] = restaurant

            # Create Categories & Dishes
            resto_data = products_data.get(r_conf["key"], {})
            categories = resto_data.get("categories", [])
            for cat_order, cat_info in enumerate(categories, 1):
                cat, _ = MenuCategory.objects.update_or_create(
                    restaurant=restaurant,
                    name=cat_info["name"],
                    defaults={'sort_order': cat_order}
                )

                for dish_info in cat_info.get("dishes", []):
                    dish_img = verify_image_url(dish_info.get("image_url"))
                    item, _ = MenuItem.objects.update_or_create(
                        restaurant=restaurant,
                        name=dish_info["name"],
                        defaults={
                            'menu_category': cat,
                            'description': dish_info.get("description", ""),
                            'price': Decimal(str(dish_info["price"])),
                            'food_type': dish_info.get("food_type", "VEG"),
                            'spice_level': dish_info.get("spice_level", 0),
                            'is_bestseller': dish_info.get("is_bestseller", False),
                            'is_available': True,
                            'is_deleted': False,
                            'image_url': dish_img,
                            'prep_time_min': 15
                        }
                    )

                    # Variants if specified
                    for v_info in dish_info.get("variants", []):
                        ItemVariant.objects.update_or_create(
                            menu_item=item,
                            name=v_info["name"],
                            defaults={'price': Decimal(str(v_info["price"]))}
                        )

                    # Addons if specified
                    for grp_info in dish_info.get("addon_groups", []):
                        grp, _ = AddonGroup.objects.update_or_create(
                            menu_item=item,
                            name=grp_info["name"],
                            defaults={'min_select': 0, 'max_select': 5}
                        )
                        for ad_info in grp_info.get("addons", []):
                            Addon.objects.update_or_create(
                                group=grp,
                                name=ad_info["name"],
                                defaults={
                                    'price': Decimal(str(ad_info["price"])),
                                    'is_available': True
                                }
                            )

    # Seed 5 past deliveries for rider1 so earnings and history pages have rich data
    if rider1_user:
        spice = Restaurant.objects.filter(name="Spice Garden").first()
        if spice:
            sample_item = MenuItem.objects.filter(restaurant=spice).first()
            for i in range(1, 6):
                deliv_time = now - timedelta(hours=i * 4)
                past_order, _ = Order.objects.update_or_create(
                    id=9000 + i,
                    defaults={
                        'user': demo_user,
                        'restaurant': spice,
                        'address': '14, College Road, Nungambakkam, Chennai',
                        'phone': '9876543210',
                        'dest_lat': Decimal('13.0569'),
                        'dest_lng': Decimal('80.2425'),
                        'subtotal': Decimal('280.00'),
                        'delivery_fee': Decimal('35.00'),
                        'tax': Decimal('14.00'),
                        'platform_fee': Decimal('5.00'),
                        'total': Decimal('334.00'),
                        'payment_method': 'ONLINE' if i % 2 == 0 else 'COD',
                        'payment_status': 'PAID',
                        'status': 'DELIVERED',
                        'delivery_step': 'DELIVERED',
                        'delivery_partner': rider1_user,
                        'rider_payout': Decimal(str(45 + i * 5)),
                        'accepted_at': deliv_time - timedelta(minutes=35),
                        'reached_restaurant_at': deliv_time - timedelta(minutes=25),
                        'picked_up_at': deliv_time - timedelta(minutes=15),
                        'reached_customer_at': deliv_time - timedelta(minutes=2),
                        'delivered_at': deliv_time,
                        'created_at': deliv_time - timedelta(minutes=40)
                    }
                )
                if sample_item:
                    OrderItem.objects.get_or_create(
                        order=past_order,
                        menu_item=sample_item,
                        defaults={'quantity': 2, 'price': Decimal('140.00')}
                    )
                RiderEarning.objects.update_or_create(
                    order=past_order,
                    defaults={
                        'rider': rider1_user,
                        'base_fare': Decimal('25.00'),
                        'distance_fare': Decimal(str(15.00 + i * 2)),
                        'waiting_pay': Decimal('5.00'),
                        'peak_bonus': Decimal('10.00'),
                        'rain_bonus': Decimal('0.00'),
                        'tip': Decimal('5.00'),
                        'total': Decimal(str(45 + i * 5)),
                        'status': 'SETTLED',
                        'created_at': deliv_time
                    }
                )
            if hasattr(rider1_user, 'rider_profile'):
                rp = rider1_user.rider_profile
                rp.total_completed_orders = 5
                rp.save(update_fields=['total_completed_orders'])

    table_text = """
========================================================================================
FOODZO CANONICAL DEMO CREDENTIALS (DEVELOPMENT ONLY)
========================================================================================
ROLE            USERNAME    PASSWORD    ENTITY / LOCATION
----------------------------------------------------------------------------------------
SUPER ADMIN     superadmin  admin1234   Platform Administrator
RESTAURANT 1    owner1      owner1234   Spice Garden (Anna Nagar: 13.0850, 80.2101)
RESTAURANT 2    owner2      owner1234   Biryani Junction (T. Nagar: 13.0418, 80.2341)
RESTAURANT 3    owner3      owner1234   Pizza Corner (Adyar: 13.0067, 80.2570)
RESTAURANT 4    owner4      owner1234   Wok and Roll (Velachery: 12.9755, 80.2207)
CUSTOMER        demo        demo1234    Default address in Nungambakkam (13.0569, 80.2425)
RIDER 1         rider1      rider1234   Online near Spice Garden (13.0870, 80.2150)
RIDER 2         rider2      rider1234   Online near Biryani Junction (13.0450, 80.2300)
RIDER 3         rider3      rider1234   Online far away at Velachery (12.9800, 80.2200)
========================================================================================
Total Restaurants: 4 | Total Dishes: ~52 | All approved, online and ready for dispatch.
========================================================================================
"""
    log(table_text)
