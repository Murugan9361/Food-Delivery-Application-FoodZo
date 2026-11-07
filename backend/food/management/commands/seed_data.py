import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem, ItemVariant,
    AddonGroup, Addon, Coupon, Address, Review, Order, OrderItem,
    OrderEvent, Wallet, WalletTransaction, Notification, Collection, SupportTicket,
    RiderProfile, CustomerProfile, AuditLog, AdminAlert, PlatformSetting, Payout, RiderLocationHistory
)
from food.alert_engine import evaluate_admin_alerts


class Command(BaseCommand):
    help = 'Seed database with FoodZo premium Swiggy-style demo data'

    def handle(self, *args, **options):
        # 0. Create superadmin user (TC311, TC320)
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
            defaults={'role': 'SUPER_ADMIN', 'full_name': 'Chief Platform Administrator', 'phone': '9999999990'}
        )
        Wallet.objects.get_or_create(user=superadmin)

        # 1. Create superuser admin
        admin_user, _ = User.objects.get_or_create(
            username='admin', defaults={'email': 'admin@foodzo.com', 'is_staff': True, 'is_superuser': True}
        )
        admin_user.set_password('admin1234')
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save()
        UserProfile.objects.update_or_create(
            user=admin_user,
            defaults={'role': 'ADMIN', 'phone': '9999999999', 'full_name': 'System Administrator'}
        )

        # 2. Create demo customer and 20 customers
        demo_cust, _ = User.objects.get_or_create(
            username='demo', defaults={'email': 'demo@foodzo.com'}
        )
        demo_cust.set_password('demo1234')
        demo_cust.save()
        UserProfile.objects.update_or_create(
            user=demo_cust,
            defaults={'role': 'CUSTOMER', 'phone': '9876543210', 'full_name': 'Karthik Raja'}
        )
        CustomerProfile.objects.update_or_create(user=demo_cust, defaults={'is_blocked': False})

        # Create wallet with ₹200 balance for demo customer
        wallet, _ = Wallet.objects.get_or_create(user=demo_cust)
        wallet.balance = Decimal('200.00')
        wallet.save(update_fields=['balance'])
        if not wallet.transactions.exists():
            WalletTransaction.objects.create(
                wallet=wallet, amount=Decimal('200.00'), type='CREDIT',
                description='Welcome bonus FoodZo Cash'
            )

        # Seed 19 more customers (total 20 customers, with customer20 blocked)
        all_customers = [demo_cust]
        for c_idx in range(2, 21):
            c_user, _ = User.objects.get_or_create(
                username=f'customer{c_idx}',
                defaults={'email': f'customer{c_idx}@foodzo.com'}
            )
            c_user.set_password('demo1234')
            c_user.save()
            UserProfile.objects.update_or_create(
                user=c_user,
                defaults={'role': 'CUSTOMER', 'phone': f'98765432{c_idx:02d}', 'full_name': f'Diner User {c_idx}'}
            )
            is_blocked = (c_idx == 20)
            CustomerProfile.objects.update_or_create(
                user=c_user,
                defaults={
                    'is_blocked': is_blocked,
                    'blocked_reason': 'Account suspended due to policy violation' if is_blocked else ''
                }
            )
            c_wallet, _ = Wallet.objects.get_or_create(user=c_user)
            if c_wallet.balance == 0:
                c_wallet.balance = Decimal('100.00')
                c_wallet.save(update_fields=['balance'])
            all_customers.append(c_user)

        # 3. Create demo delivery partners (rider, rider1 to rider8: 8 riders)
        demo_rider, _ = User.objects.get_or_create(
            username='rider', defaults={'email': 'rider@foodzo.com'}
        )
        demo_rider.set_password('rider1234')
        demo_rider.save()
        UserProfile.objects.update_or_create(
            user=demo_rider,
            defaults={
                'role': 'DELIVERY', 'phone': '9876543211', 'full_name': 'Murugan Selvam',
                'is_online': True, 'current_lat': Decimal('13.0425'), 'current_lng': Decimal('80.2350'),
                'last_location_time': timezone.now()
            }
        )
        RiderProfile.objects.update_or_create(
            user=demo_rider,
            defaults={'approval_status': 'APPROVED', 'vehicle_type': 'Bike', 'vehicle_number': 'TN-01-AB-1234'}
        )

        rider_configs = [
            # username, full_name, approval, is_online, stale_mins, vehicle
            ('rider1', 'Senthil Kumar (Rider 1)', 'APPROVED', True, 0, 'Honda Activa (TN-09-CD-1111)'),
            ('rider2', 'Vignesh Raj (Rider 2)', 'APPROVED', True, 0, 'Bajaj Pulsar (TN-07-EF-2222)'),
            ('rider3', 'Kannan Mani (Rider 3 - Stale)', 'APPROVED', True, 15, 'TVS Jupiter (TN-05-GH-3333)'),
            ('rider4', 'Arun Prasad (Rider 4 - Pending)', 'PENDING', False, 0, 'Hero Splendor (TN-03-IJ-4444)'),
            ('rider5', 'Vijay Anand (Rider 5 - Suspended)', 'SUSPENDED', False, 0, 'Royal Enfield (TN-01-KL-5555)'),
            ('rider6', 'Suresh Babu (Rider 6)', 'APPROVED', True, 0, 'Ather 450X (TN-10-MN-6666)'),
            ('rider7', 'Deepak Nathan (Rider 7)', 'APPROVED', True, 0, 'Yamaha Ray (TN-02-OP-7777)'),
            ('rider8', 'Ganesh Moorthy (Rider 8)', 'APPROVED', False, 0, 'Suzuki Access (TN-08-QR-8888)'),
        ]

        seeded_riders = [demo_rider]
        for r_uname, r_name, r_appr, r_online, r_stale, r_veh in rider_configs:
            ru, _ = User.objects.get_or_create(
                username=r_uname, defaults={'email': f'{r_uname}@foodzo.com'}
            )
            ru.set_password('rider1234')
            ru.save()
            loc_time = timezone.now() - timedelta(minutes=r_stale) if r_stale > 0 else timezone.now()
            UserProfile.objects.update_or_create(
                user=ru,
                defaults={
                    'role': 'DELIVERY', 'phone': f'98765433{r_uname[-1]}0', 'full_name': r_name,
                    'is_online': r_online, 'current_lat': Decimal('13.0440'), 'current_lng': Decimal('80.2360'),
                    'last_location_time': loc_time
                }
            )
            RiderProfile.objects.update_or_create(
                user=ru,
                defaults={
                    'approval_status': r_appr,
                    'vehicle_type': 'Bike',
                    'vehicle_number': r_veh.split('(')[-1].replace(')', '') if '(' in r_veh else 'TN-01-XX-9999',
                    'status_reason': 'Automated demo seeding' if r_appr != 'APPROVED' else ''
                }
            )
            seeded_riders.append(ru)

        # 4. Create Approved Restaurant Owner
        owner1, _ = User.objects.get_or_create(
            username='owner1', defaults={'email': 'owner1@foodzo.com'}
        )
        owner1.set_password('owner1234')
        owner1.save()
        UserProfile.objects.update_or_create(
            user=owner1,
            defaults={'role': 'RESTAURANT_OWNER', 'phone': '9876543220', 'full_name': 'Annamalai Chettiar'}
        )

        # 5. Create Pending Restaurant Owner
        owner2, _ = User.objects.get_or_create(
            username='owner2', defaults={'email': 'owner2@foodzo.com'}
        )
        owner2.set_password('owner2345')
        owner2.save()
        UserProfile.objects.update_or_create(
            user=owner2,
            defaults={'role': 'RESTAURANT_OWNER', 'phone': '9876543221', 'full_name': 'Priya Sundaram'}
        )

        # Pending restaurant owned by owner2
        Restaurant.objects.update_or_create(
            owner=owner2,
            defaults={
                'name': 'The Coastal Catch',
                'cuisine': 'Seafood',
                'cuisines': 'Seafood, South Indian',
                'address': '18, Marina Beach Road, Santhome, Chennai',
                'lat': Decimal('13.0335'),
                'lng': Decimal('80.2785'),
                'is_approved': False,
                'is_open': False,
                'is_accepting_orders': False,
            }
        )

        # Saved Addresses for Demo Customer
        Address.objects.get_or_create(
            user=demo_cust,
            label='Home',
            defaults={
                'address_line': 'Flat 302, Green Meadows, 4th Main Road, T. Nagar, Chennai',
                'landmark': 'Opposite Panagal Park',
                'lat': Decimal('13.0410'),
                'lng': Decimal('80.2330'),
                'is_default': True,
            }
        )
        Address.objects.get_or_create(
            user=demo_cust,
            label='Work',
            defaults={
                'address_line': 'Tidel Park, 5th Floor, Rajiv Gandhi IT Expressway, Taramani, Chennai',
                'landmark': 'Near CSIR Road Junction',
                'lat': Decimal('12.9892'),
                'lng': Decimal('80.2476'),
                'is_default': False,
            }
        )

        # 6. Seed Restaurants (Chennai coordinates)
        restaurants_data = [
            {
                'name': 'Anjappar Chettinad Restaurant',
                'owner': owner1,
                'cuisine': 'Chettinad',
                'cuisines': 'Chettinad, Biryani, South Indian',
                'address': '7, Usman Road, T. Nagar, Chennai',
                'lat': Decimal('13.0405'),
                'lng': Decimal('80.2335'),
                'avg_rating': Decimal('4.5'),
                'rating_count': 1420,
                'delivery_time_min': 28,
                'price_for_two': 500,
                'is_pure_veg': False,
                'is_approved': True,
                'is_open': True,
                'is_accepting_orders': True,
                'prep_time_min': 20,
                'delivery_radius_km': Decimal('8.0'),
                'commission_percent': Decimal('15.0'),
                'offer_text': '50% OFF up to ₹100',
                'image_url': 'https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1544025162-d76694265947?w=1200&auto=format&fit=crop&q=80',
            },
            {
                'name': 'Murugan Idli Shop',
                'cuisine': 'South Indian',
                'cuisines': 'South Indian, Pure Veg, Breakfast',
                'address': '46/1, North Usman Road, T. Nagar, Chennai',
                'lat': Decimal('13.0430'),
                'lng': Decimal('80.2345'),
                'avg_rating': Decimal('4.6'),
                'rating_count': 3240,
                'delivery_time_min': 22,
                'price_for_two': 250,
                'is_pure_veg': True,
                'is_approved': True,
                'is_open': True,
                'is_accepting_orders': True,
                'prep_time_min': 15,
                'delivery_radius_km': Decimal('6.0'),
                'offer_text': '20% OFF up to ₹50',
                'image_url': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=1200&auto=format&fit=crop&q=80',
            },
            {
                'name': 'Dindigul Thalappakatti Biryani',
                'cuisine': 'Biryani',
                'cuisines': 'Biryani, Non-Veg, Barbecue',
                'address': '12, Cathedral Road, Gopalapuram, Chennai',
                'lat': Decimal('13.0485'),
                'lng': Decimal('80.2520'),
                'avg_rating': Decimal('4.4'),
                'rating_count': 2100,
                'delivery_time_min': 35,
                'price_for_two': 650,
                'is_pure_veg': False,
                'is_approved': True,
                'is_open': True,
                'is_accepting_orders': True,
                'prep_time_min': 25,
                'delivery_radius_km': Decimal('10.0'),
                'offer_text': 'Flat ₹75 OFF on Biryani',
                'image_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=1200&auto=format&fit=crop&q=80',
            },
            {
                'name': 'Sangeetha Veg Restaurant',
                'cuisine': 'South Indian',
                'cuisines': 'South Indian, North Indian, Pure Veg',
                'address': '24, Gandhi Road, Adyar, Chennai',
                'lat': Decimal('13.0067'),
                'lng': Decimal('80.2558'),
                'avg_rating': Decimal('4.3'),
                'rating_count': 1850,
                'delivery_time_min': 30,
                'price_for_two': 350,
                'is_pure_veg': True,
                'is_approved': True,
                'is_open': True,
                'is_accepting_orders': True,
                'prep_time_min': 20,
                'delivery_radius_km': Decimal('7.0'),
                'offer_text': 'Free Delivery on ₹249+',
                'image_url': 'https://images.unsplash.com/photo-1610192244261-3f33de3f55e4?w=600&auto=format&fit=crop&q=80',
                'banner_url': 'https://images.unsplash.com/photo-1610192244261-3f33de3f55e4?w=1200&auto=format&fit=crop&q=80',
            },
        ]

        restaurants = []
        for rdata in restaurants_data:
            r, _ = Restaurant.objects.update_or_create(
                name=rdata['name'],
                defaults=rdata
            )
            restaurants.append(r)

        anjappar = restaurants[0]

        # 7. Seed Menu Categories, Items, Variants & Addons for Anjappar
        cat_starters, _ = MenuCategory.objects.get_or_create(
            restaurant=anjappar, name='Starters', defaults={'sort_order': 0}
        )
        cat_biryani, _ = MenuCategory.objects.get_or_create(
            restaurant=anjappar, name='Biryani Specials', defaults={'sort_order': 1}
        )
        cat_curries, _ = MenuCategory.objects.get_or_create(
            restaurant=anjappar, name='Chettinad Curries', defaults={'sort_order': 2}
        )
        cat_desserts, _ = MenuCategory.objects.get_or_create(
            restaurant=anjappar, name='Desserts & Drinks', defaults={'sort_order': 3}
        )

        # Starters
        chicken_65, _ = MenuItem.objects.update_or_create(
            restaurant=anjappar, name='Anjappar Chicken 65',
            defaults={
                'menu_category': cat_starters,
                'category': 'Starters',
                'description': 'Crispy deep-fried chicken cubes tossed in curry leaves, green chillies, and crushed pepper.',
                'price': Decimal('260.00'),
                'is_veg': False,
                'food_type': 'NON_VEG',
                'spice_level': 2,
                'is_bestseller': True,
                'image_url': 'https://images.unsplash.com/photo-1610057099443-fde8c4d50f91?w=400&auto=format&fit=crop&q=80',
            }
        )

        # Biryani with Variants and Addons
        mutton_biryani, _ = MenuItem.objects.update_or_create(
            restaurant=anjappar, name='Chettinad Mutton Biryani',
            defaults={
                'menu_category': cat_biryani,
                'category': 'Biryani Specials',
                'description': 'Aromatic seeraga samba rice cooked with tender farm-fresh goat meat and traditional stone-ground spices.',
                'price': Decimal('380.00'),
                'is_veg': False,
                'food_type': 'NON_VEG',
                'spice_level': 2,
                'is_bestseller': True,
                'image_url': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=400&auto=format&fit=crop&q=80',
            }
        )

        # Add Variants to Mutton Biryani
        ItemVariant.objects.get_or_create(
            menu_item=mutton_biryani, name='Regular (1 Person)',
            defaults={'price': Decimal('380.00')}
        )
        ItemVariant.objects.get_or_create(
            menu_item=mutton_biryani, name='Bucket (2-3 Persons)',
            defaults={'price': Decimal('720.00')}
        )

        # Add Addon Groups to Mutton Biryani
        addon_group1, _ = AddonGroup.objects.get_or_create(
            menu_item=mutton_biryani, name='Choice of Accompaniment',
            defaults={'min_select': 0, 'max_select': 2}
        )
        Addon.objects.get_or_create(group=addon_group1, name='Extra Onion Raita', defaults={'price': Decimal('30.00')})
        Addon.objects.get_or_create(group=addon_group1, name='Special Salna Gravy', defaults={'price': Decimal('40.00')})
        Addon.objects.get_or_create(group=addon_group1, name='Boiled Egg', defaults={'price': Decimal('20.00')})

        # Curries
        MenuItem.objects.update_or_create(
            restaurant=anjappar, name='Chettinad Pepper Chicken',
            defaults={
                'menu_category': cat_curries,
                'category': 'Chettinad Curries',
                'description': 'Fiery black pepper roasted chicken gravy prepared in cold-pressed gingelly oil.',
                'price': Decimal('310.00'),
                'is_veg': False,
                'food_type': 'NON_VEG',
                'spice_level': 3,
                'is_bestseller': True,
                'image_url': 'https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?w=400&auto=format&fit=crop&q=80',
            }
        )

        # Desserts
        MenuItem.objects.update_or_create(
            restaurant=anjappar, name='Elaneer Payasam',
            defaults={
                'menu_category': cat_desserts,
                'category': 'Desserts & Drinks',
                'description': 'Delicate tender coconut pulp simmered in reduced cardamom milk with toasted cashews.',
                'price': Decimal('140.00'),
                'is_veg': True,
                'food_type': 'VEG',
                'spice_level': 0,
                'is_bestseller': False,
                'image_url': 'https://images.unsplash.com/photo-1551024709-8f23befc6f87?w=400&auto=format&fit=crop&q=80',
            }
        )

        # 8. Seed Curated Collections
        col_biryani, _ = Collection.objects.get_or_create(
            slug='biryani-feasts',
            defaults={
                'name': 'Biryani Feasts',
                'description': 'Aromatic claypot, seeraga samba & dum biryanis',
                'image': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=600&auto=format&fit=crop&q=80',
                'sort_order': 1,
            }
        )
        col_biryani.restaurants.set([restaurants[0], restaurants[2]])

        col_veg, _ = Collection.objects.get_or_create(
            slug='pure-veg-specials',
            defaults={
                'name': 'Pure Veg Delights',
                'description': 'Authentic traditional South Indian pure veg kitchens',
                'image': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=600&auto=format&fit=crop&q=80',
                'sort_order': 2,
            }
        )
        col_veg.restaurants.set([restaurants[1], restaurants[3]])

        col_top, _ = Collection.objects.get_or_create(
            slug='top-rated-chennai',
            defaults={
                'name': 'Top Rated in Town',
                'description': 'Celebrated 4.3+ star restaurants with fast delivery',
                'image': 'https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=600&auto=format&fit=crop&q=80',
                'sort_order': 3,
            }
        )
        col_top.restaurants.set(restaurants)

        # 9. Seed Coupons
        Coupon.objects.get_or_create(
            code='WELCOME50',
            defaults={
                'description': '50% OFF up to ₹100 on your first food order',
                'discount_type': 'PERCENT',
                'value': Decimal('50.00'),
                'min_order': Decimal('149.00'),
                'max_discount': Decimal('100.00'),
                'first_order_only': True,
                'is_active': True,
            }
        )
        Coupon.objects.get_or_create(
            code='FLAT75',
            defaults={
                'description': 'Flat ₹75 OFF on orders above ₹399',
                'discount_type': 'FLAT',
                'value': Decimal('75.00'),
                'min_order': Decimal('399.00'),
                'first_order_only': False,
                'is_active': True,
            }
        )
        # Restaurant specific coupon for Anjappar
        Coupon.objects.get_or_create(
            code='ANJAPPAR20',
            defaults={
                'restaurant': anjappar,
                'description': 'Exclusive 20% OFF at Anjappar Chettinad',
                'discount_type': 'PERCENT',
                'value': Decimal('20.00'),
                'min_order': Decimal('300.00'),
                'max_discount': Decimal('80.00'),
                'first_order_only': False,
                'is_active': True,
            }
        )

        # 10. Seed Analytics Data: 60 past delivered orders across 30 days for Anjappar
        now = timezone.now()
        existing_past = Order.objects.filter(restaurant=anjappar, status='DELIVERED').count()
        if existing_past < 50:
            for i in range(60):
                days_ago = random.randint(0, 29)
                hours_ago = random.randint(11, 22)
                order_time = now - timedelta(days=days_ago, hours=(24 - hours_ago), minutes=random.randint(5, 55))

                sub = Decimal(str(random.choice([380, 520, 640, 760, 920, 1100])))
                tax = round(sub * Decimal('0.05'), 2)
                dfee = Decimal('25.00')
                disc = Decimal('50.00') if random.random() > 0.6 else Decimal('0.00')
                tot = sub + tax + dfee - disc
                comm = round((sub - disc) * Decimal('0.15'), 2)
                earn = (sub - disc) - comm

                past_order = Order.objects.create(
                    user=demo_cust,
                    restaurant=anjappar,
                    address='Flat 302, Green Meadows, 4th Main Road, T. Nagar, Chennai',
                    phone='9876543210',
                    dest_lat=Decimal('13.0410'),
                    dest_lng=Decimal('80.2330'),
                    subtotal=sub,
                    delivery_fee=dfee,
                    tax=tax,
                    platform_fee=Decimal('5.00'),
                    discount=disc,
                    total=tot,
                    restaurant_earning=earn,
                    commission_amount=comm,
                    status='DELIVERED',
                    payment_method=random.choice(['UPI', 'CARD', 'COD']),
                    payment_status='PAID',
                    delivery_partner=demo_rider,
                    delivered_at=order_time + timedelta(minutes=32),
                )
                Order.objects.filter(pk=past_order.pk).update(created_at=order_time, updated_at=order_time)

                OrderItem.objects.create(
                    order=past_order,
                    menu_item=mutton_biryani,
                    quantity=random.choice([1, 2]),
                    price=sub,
                    unit_price=Decimal('380.00'),
                )
                OrderEvent.objects.create(order=past_order, status='DELIVERED')

        # 11. Seed a sample review with owner reply
        latest_deliv = Order.objects.filter(restaurant=anjappar, status='DELIVERED').first()
        if latest_deliv and not hasattr(latest_deliv, 'review'):
            Review.objects.create(
                order=latest_deliv,
                user=demo_cust,
                restaurant=anjappar,
                restaurant_rating=5,
                rider_rating=5,
                comment='Outstanding Mutton Biryani! Meltingly tender meat and prompt delivery.',
                owner_reply='Thank you so much Karthik! We take immense pride in our authentic Chettinad flavors.',
                replied_at=timezone.now(),
            )

        # 12. Seed sample Notifications
        Notification.objects.get_or_create(
            user=demo_cust,
            title='Welcome to FoodZo! 🍛',
            defaults={
                'body': 'Enjoy ₹200 introductory FoodZo Cash in your wallet. Use code WELCOME50 on checkout!',
                'is_read': False,
            }
        )

        # 13. Seed sample Support Ticket
        SupportTicket.objects.get_or_create(
            user=demo_cust,
            issue_type='ACCOUNT',
            defaults={
                'message': 'How do I share my referral link with friends?',
                'status': 'RESOLVED',
            }
        )

        # 14. Ensure 8 Restaurants with 1 PENDING and 1 SUSPENDED (TC327, TC339)
        # Coastal Catch is PENDING
        coastal = Restaurant.objects.filter(name='The Coastal Catch').first()
        if coastal:
            coastal.approval_status = 'PENDING'
            coastal.is_approved = False
            coastal.save()

        # Set Little Italy as SUSPENDED
        little_italy = Restaurant.objects.filter(name__icontains='Little Italy').first()
        if little_italy:
            little_italy.approval_status = 'SUSPENDED'
            little_italy.is_approved = False
            little_italy.is_accepting_orders = False
            little_italy.status_reason = 'Hygiene inspection pending audit'
            little_italy.save()

        # Ensure others are APPROVED
        for r in Restaurant.objects.exclude(name__in=['The Coastal Catch', 'Little Italy Trattoria']):
            if r.approval_status != 'SUSPENDED':
                r.approval_status = 'APPROVED'
                r.is_approved = True
                r.save()

        # 15. Seed Live Orders in every status (including stuck and delayed)
        r1 = seeded_riders[1]  # rider1
        # Order 1: Stuck PLACED (> 3 mins)
        stuck_order, _ = Order.objects.get_or_create(
            address='12 Anna Salai, Chennai',
            phone='9876543210',
            restaurant=anjappar,
            user=demo_cust,
            status='PLACED',
            defaults={
                'dest_lat': Decimal('13.0450'),
                'dest_lng': Decimal('80.2350'),
                'subtotal': Decimal('450.00'),
                'delivery_fee': Decimal('25.00'),
                'tax': Decimal('22.50'),
                'platform_fee': Decimal('5.00'),
                'total': Decimal('502.50'),
                'payment_method': 'COD',
            }
        )
        Order.objects.filter(pk=stuck_order.pk).update(
            created_at=now - timedelta(minutes=10),
            updated_at=now - timedelta(minutes=10)
        )

        # Order 2: ACCEPTED
        Order.objects.get_or_create(
            address='25 Mount Road, Chennai',
            phone='9876543210',
            restaurant=anjappar,
            user=demo_cust,
            status='ACCEPTED',
            defaults={
                'dest_lat': Decimal('13.0420'),
                'dest_lng': Decimal('80.2360'),
                'subtotal': Decimal('380.00'),
                'delivery_fee': Decimal('25.00'),
                'tax': Decimal('19.00'),
                'platform_fee': Decimal('5.00'),
                'total': Decimal('429.00'),
                'payment_method': 'UPI',
                'payment_status': 'PAID',
                'delivery_partner': r1,
                'accepted_at': now - timedelta(minutes=5),
            }
        )

        # Order 3: PREPARING
        Order.objects.get_or_create(
            address='44 G.N. Chetty Road, Chennai',
            phone='9876543210',
            restaurant=anjappar,
            user=demo_cust,
            status='PREPARING',
            defaults={
                'dest_lat': Decimal('13.0415'),
                'dest_lng': Decimal('80.2345'),
                'subtotal': Decimal('520.00'),
                'delivery_fee': Decimal('25.00'),
                'tax': Decimal('26.00'),
                'platform_fee': Decimal('5.00'),
                'total': Decimal('576.00'),
                'payment_method': 'CARD',
                'payment_status': 'PAID',
                'delivery_partner': r1,
                'prep_time_min': 20,
            }
        )

        # Order 4: Stuck READY (no rider > 10m)
        stuck_ready, _ = Order.objects.get_or_create(
            address='88 Kodambakkam High Road, Chennai',
            phone='9876543210',
            restaurant=anjappar,
            user=demo_cust,
            status='READY',
            defaults={
                'dest_lat': Decimal('13.0480'),
                'dest_lng': Decimal('80.2300'),
                'subtotal': Decimal('320.00'),
                'delivery_fee': Decimal('25.00'),
                'tax': Decimal('16.00'),
                'platform_fee': Decimal('5.00'),
                'total': Decimal('366.00'),
                'payment_method': 'COD',
            }
        )
        Order.objects.filter(pk=stuck_ready.pk).update(
            created_at=now - timedelta(minutes=25),
            updated_at=now - timedelta(minutes=15)
        )

        # Order 5: Delayed OUT_FOR_DELIVERY (> ETA + 10m)
        delayed_order, _ = Order.objects.get_or_create(
            address='90 Cathedral Road, Chennai',
            phone='9876543210',
            restaurant=anjappar,
            user=demo_cust,
            status='OUT_FOR_DELIVERY',
            defaults={
                'dest_lat': Decimal('13.0460'),
                'dest_lng': Decimal('80.2450'),
                'subtotal': Decimal('600.00'),
                'delivery_fee': Decimal('25.00'),
                'tax': Decimal('30.00'),
                'platform_fee': Decimal('5.00'),
                'total': Decimal('660.00'),
                'payment_method': 'UPI',
                'payment_status': 'PAID',
                'delivery_partner': r1,
                'estimated_minutes': 25,
                'partner_lat': Decimal('13.0440'),
                'partner_lng': Decimal('80.2390'),
            }
        )
        Order.objects.filter(pk=delayed_order.pk).update(
            created_at=now - timedelta(minutes=85),
            updated_at=now - timedelta(minutes=30)
        )

        # 16. Seed Sample Audit Trail
        if not AuditLog.objects.exists():
            AuditLog.objects.create(
                actor=superadmin,
                action='RESTAURANT_APPROVE',
                target_type='Restaurant',
                target_id=str(anjappar.id),
                before={'approval_status': 'PENDING'},
                after={'approval_status': 'APPROVED'},
                reason='Initial platform onboarding approval',
                ip='127.0.0.1',
                user_agent='FoodZo SuperAdmin Dashboard/1.0'
            )
            AuditLog.objects.create(
                actor=superadmin,
                action='PLATFORM_SETTINGS_UPDATE',
                target_type='PlatformSetting',
                target_id='1',
                before={'commission_percent': 12},
                after={'commission_percent': 15},
                reason='Standard platform commission adjustment',
                ip='127.0.0.1',
                user_agent='FoodZo SuperAdmin Dashboard/1.0'
            )

        # 17. Evaluate and trigger initial Admin Alerts
        evaluate_admin_alerts()

        self.stdout.write(self.style.SUCCESS('FoodZo Swiggy-style database successfully seeded with Super Admin & monitoring data!'))
