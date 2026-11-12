from decimal import Decimal
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken
from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem, ItemVariant,
    AddonGroup, Addon, Order, OrderItem, Coupon, CouponUsage,
    Address, Favorite, Review, Wallet, WalletTransaction, Notification
)


def auth_headers(user):
    token = str(RefreshToken.for_user(user).access_token)
    return {'HTTP_AUTHORIZATION': f'Bearer {token}'}


def make_user(username, role='CUSTOMER', password='testpass123', is_online=True, phone=None):
    user, _ = User.objects.get_or_create(
        username=username,
        defaults={'email': f'{username}@test.com', 'first_name': username.capitalize()}
    )
    user.set_password(password)
    user.save()
    if phone is None:
        import hashlib
        digits = ''.join(c for c in hashlib.md5(username.encode()).hexdigest() if c.isdigit())[:9].ljust(9, '1')
        phone = f"9{digits}"
    UserProfile.objects.update_or_create(
        user=user,
        defaults={'role': role, 'is_online': is_online, 'phone': phone, 'is_email_verified': True}
    )
    return user


def make_restaurant(owner=None, name='Test Diner', is_approved=True, is_open=True, is_accepting_orders=True, **kwargs):
    defaults = {
        'approval_status': 'APPROVED' if is_approved else 'PENDING',
        'cuisine': 'Multi-Cuisine',
        'address': '123 Test Street, T. Nagar, Chennai',
        'lat': Decimal('13.0418'),
        'lng': Decimal('80.2341'),
        'is_approved': is_approved,
        'is_open': is_open,
        'is_accepting_orders': is_accepting_orders,
        'delivery_radius_km': Decimal('7.0'),
        'delivery_time_min': 25,
        'min_order': Decimal('100.00'),
        'packaging_charge': Decimal('10.00'),
        'commission_percent': Decimal('15.0'),
    }
    defaults.update(kwargs)
    if owner:
        defaults['owner'] = owner
    return Restaurant.objects.create(name=name, **defaults)


def make_category(restaurant, name='Main Course', sort_order=0):
    return MenuCategory.objects.create(restaurant=restaurant, name=name, sort_order=sort_order)


def make_item(restaurant, name='Biryani', price='200.00', category=None, is_available=True, food_type='NON_VEG', **kwargs):
    defaults = {
        'price': Decimal(str(price)),
        'is_available': is_available,
        'food_type': food_type,
        'is_veg': (food_type == 'VEG'),
        'prep_time_min': 20,
    }
    defaults.update(kwargs)
    if category:
        defaults['menu_category'] = category
    return MenuItem.objects.create(restaurant=restaurant, name=name, **defaults)


def make_coupon(code='DISCOUNT20', discount_type='PERCENT', value='20.00', min_order='100.00', restaurant=None, **kwargs):
    defaults = {
        'discount_type': discount_type,
        'value': Decimal(str(value)),
        'min_order': Decimal(str(min_order)),
        'max_discount': Decimal('100.00') if discount_type == 'PERCENT' else None,
        'is_active': True,
        'is_visible': True,
    }
    defaults.update(kwargs)
    if restaurant:
        defaults['restaurant'] = restaurant
    return Coupon.objects.create(code=code, **defaults)


def make_order(customer, restaurant, items=None, total='250.00', status='PLACED', **kwargs):
    defaults = {
        'address': 'Flat 4B, Anna Nagar, Chennai',
        'phone': '9876543210',
        'dest_lat': Decimal('13.0500'),
        'dest_lng': Decimal('80.2400'),
        'subtotal': Decimal(str(total)),
        'total': Decimal(str(total)),
        'payment_method': 'COD',
        'payment_status': 'PENDING',
        'status': status,
        'delivery_otp': '1234',
    }
    defaults.update(kwargs)
    order = Order.objects.create(user=customer, restaurant=restaurant, **defaults)
    if items:
        for it in items:
            OrderItem.objects.create(
                order=order,
                menu_item=it['item'],
                quantity=it.get('quantity', 1),
                price=Decimal(str(it.get('price', it['item'].price))),
                unit_price=Decimal(str(it['item'].price)),
                variant_name=it.get('variant_name', ''),
                addons=it.get('addons', [])
            )
    return order
