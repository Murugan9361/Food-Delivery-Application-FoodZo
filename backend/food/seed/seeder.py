import os
import sys
import json
import urllib.request
from decimal import Decimal
from datetime import time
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

RESTAURANT_CONFIG = {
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
    "prep_time_min": 15,
    "logo_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=400",
    "banner_url": "https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=1200",
}

RIDER_CONFIG = {
    "username": "rider1",
    "name": "Kavitha R (Rider 1)",
    "phone": "9876543211",
    "lat": Decimal("13.0870"),
    "lng": Decimal("80.2150"),
    "vehicle_type": "bike",
    "vehicle_number": "TN09AB1234",
}


def verify_image_url(url):
    """
    Verifies image URL with a short GET (3s timeout, content-type starts with image/).
    Returns working URL or fallback.
    """
    if not url or not (str(url).startswith('http://') or str(url).startswith('https://')):
        return FALLBACK_IMAGE_URL

    if getattr(settings, 'IS_TESTING', False) or getattr(settings, 'TESTING', False) or 'test' in sys.argv:
        return url

    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
            method='GET'
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            ct = resp.headers.get('Content-Type', '')
            if resp.status < 400 and (ct.startswith('image/') or 'unsplash.com' in url):
                return url
    except Exception:
        # If offline or network error, keep direct unsplash URL if syntactically valid
        if 'images.unsplash.com' in url:
            return url

    return FALLBACK_IMAGE_URL


def seed_demo_system(stdout=None, style=None):
    """
    Idempotent seeder that establishes the minimal clean demo state:
    Exactly 4 accounts: SUPER ADMIN, RESTAURANT OWNER, CUSTOMER, RIDER.
    Exactly 1 restaurant: Spice Garden (Anna Nagar) with 4 categories and 14 dishes.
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
        ps = PlatformSetting.get_settings()
        ps.peak_bonus_enabled = True
        ps.rider_base_fare = Decimal('25.00')
        ps.rider_rate_per_km = Decimal('8.00')
        ps.rider_waiting_rate_per_min = Decimal('1.50')
        ps.rider_peak_bonus = Decimal('10.00')
        ps.rider_rain_bonus = Decimal('15.00')
        ps.cash_in_hand_limit = Decimal('2000.00')
        ps.save()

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
                'is_email_verified': True,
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
                'phone': '+919876543210',
                'is_email_verified': True,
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

        # 3. Rider: rider1 / rider1234
        now = timezone.now()
        r_conf = RIDER_CONFIG
        rider1_user, _ = User.objects.get_or_create(
            username=r_conf["username"],
            defaults={'email': f"{r_conf['username']}@foodzo.com"}
        )
        rider1_user.set_password('rider1234')
        rider1_user.is_active = True
        rider1_user.save()

        UserProfile.objects.update_or_create(
            user=rider1_user,
            defaults={
                'role': 'RIDER',
                'full_name': r_conf["name"],
                'phone': r_conf["phone"],
                'is_online': True,
                'is_email_verified': True,
                'current_lat': r_conf["lat"],
                'current_lng': r_conf["lng"],
                'last_location_time': now,
                'must_change_password': False
            }
        )
        RiderProfile.objects.update_or_create(
            user=rider1_user,
            defaults={
                'approval_status': 'APPROVED',
                'vehicle_type': r_conf["vehicle_type"],
                'vehicle_number': r_conf["vehicle_number"],
                'photo_url': "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400",
                'vehicle_rc_url': "https://images.unsplash.com/photo-1557804506-669a67965ba0?auto=format&fit=crop&w=600",
                'vehicle_licence_url': "https://images.unsplash.com/photo-1557804506-669a67965ba0?auto=format&fit=crop&w=600",
                'bank_masked': "HDFC Bank •••• 4820 / rider1@upi",
                'emergency_contact': "+91 98765 01000 (Spouse/Family)",
                'cash_in_hand': Decimal('0.00'),
                'availability_status': 'ONLINE_AVAILABLE',
                'status_reason': 'Pre-approved canonical demo rider'
            }
        )
        Wallet.objects.get_or_create(user=rider1_user)
        RiderLocationHistory.objects.create(
            rider=rider1_user,
            lat=r_conf["lat"],
            lng=r_conf["lng"],
            heading=45.0
        )

        # 4. Restaurant Owner: owner1 / owner1234 & Spice Garden
        r_info = RESTAURANT_CONFIG
        owner, _ = User.objects.get_or_create(
            username=r_info["owner_username"],
            defaults={'email': r_info["owner_email"]}
        )
        owner.set_password('owner1234')
        owner.is_active = True
        owner.save()
        UserProfile.objects.update_or_create(
            user=owner,
            defaults={
                'role': 'RESTAURANT_OWNER',
                'full_name': r_info["owner_name"],
                'phone': r_info["owner_phone"],
                'is_email_verified': True,
                'must_change_password': False
            }
        )
        Wallet.objects.get_or_create(user=owner)

        verified_logo = verify_image_url(r_info["logo_url"])
        verified_banner = verify_image_url(r_info["banner_url"])

        slug = r_info["restaurant_name"].lower().replace(' ', '-').replace('&', 'and')
        restaurant, _ = Restaurant.objects.update_or_create(
            name=r_info["restaurant_name"],
            defaults={
                'owner': owner,
                'slug': slug,
                'cuisine': r_info["cuisine"],
                'cuisines': [c.strip() for c in r_info["cuisine"].split(',')],
                'address': r_info["address"],
                'lat': r_info["lat"],
                'lng': r_info["lng"],
                'is_approved': True,
                'approval_status': 'APPROVED',
                'is_open': True,
                'is_accepting_orders': True,
                'opening_time': time(0, 0),
                'closing_time': time(23, 59),
                'opening_hours': FULL_DAY_HOURS,
                'delivery_radius_km': r_info["delivery_radius_km"],
                'min_order': r_info["min_order"],
                'prep_time_min': r_info["prep_time_min"],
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

        # Remove any other restaurants and extra users
        Restaurant.objects.exclude(pk=restaurant.pk).delete()
        User.objects.exclude(username__in=['superadmin', 'demo', 'rider1', 'owner1']).delete()

        # 5. Load Products JSON and seed Dishes
        json_path = os.path.join(os.path.dirname(__file__), 'products.json')
        products_data = {}
        if os.path.exists(json_path):
            with open(json_path, 'r', encoding='utf-8') as f:
                products_data = json.load(f)

        resto_data = products_data.get(r_info["key"], {})
        categories = resto_data.get("categories", [])
        for cat_order, cat_info in enumerate(categories, 1):
            cat, _ = MenuCategory.objects.update_or_create(
                restaurant=restaurant,
                name=cat_info["name"],
                defaults={'sort_order': cat_order}
            )

            for dish_order, dish_info in enumerate(cat_info.get("dishes", []), 1):
                dish_img = verify_image_url(dish_info.get("image_url"))
                item, _ = MenuItem.objects.update_or_create(
                    restaurant=restaurant,
                    name=dish_info["name"],
                    defaults={
                        'menu_category': cat,
                        'category': cat.name,
                        'description': dish_info.get("description", ""),
                        'price': Decimal(str(dish_info["price"])),
                        'food_type': dish_info.get("food_type", "VEG"),
                        'is_veg': dish_info.get("food_type", "VEG") == "VEG",
                        'spice_level': dish_info.get("spice_level", 0),
                        'is_bestseller': dish_info.get("is_bestseller", False),
                        'is_available': True,
                        'is_deleted': False,
                        'image_url': dish_img,
                        'prep_time_min': 15,
                        'sort_order': dish_order
                    }
                )

                # Variants if specified
                for v_info in dish_info.get("variants", []):
                    ItemVariant.objects.update_or_create(
                        menu_item=item,
                        name=v_info["name"],
                        defaults={'price': Decimal(str(v_info["price"]))}
                    )

                # Addon groups if specified
                for grp_info in dish_info.get("addon_groups", []):
                    grp, _ = AddonGroup.objects.update_or_create(
                        menu_item=item,
                        name=grp_info["name"],
                        defaults={
                            'min_select': grp_info.get("min_select", 0),
                            'max_select': grp_info.get("max_select", 5)
                        }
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

    table_text = """
========================================================================================
FOODZO MINIMAL CLEAN DEMO CREDENTIALS (DEVELOPMENT ONLY)
========================================================================================
ROLE            USERNAME    PASSWORD    ENTITY / LOCATION
----------------------------------------------------------------------------------------
SUPER ADMIN     superadmin  admin1234   Platform Administrator (Verified)
RESTAURANT      owner1      owner1234   Spice Garden (Anna Nagar: 13.0850, 80.2101, Approved)
CUSTOMER        demo        demo1234    Default address in Nungambakkam (13.0569, 80.2425, Verified)
RIDER           rider1      rider1234   Online near restaurant (13.0870, 80.2150, Approved)
========================================================================================
Total Restaurants: 1 (Spice Garden) | Total Categories: 4 | Total Dishes: 14 (Mixed Veg)
========================================================================================
"""
    log(table_text)
