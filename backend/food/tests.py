from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from decimal import Decimal
from food.models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    Coupon, Address, Favorite, Review, OrderEvent
)


def make_user(username, role, password='testpass123'):
    user, _ = User.objects.get_or_create(username=username, defaults={'email': f'{username}@test.com'})
    user.set_password(password)
    user.save()
    UserProfile.objects.update_or_create(user=user, defaults={'role': role, 'is_online': True})
    return user


def make_restaurant():
    return Restaurant.objects.create(
        name='Test Spice Corner', cuisine='South Indian', address='123 Test St, Chennai',
        lat=Decimal('13.0418'), lng=Decimal('80.2341'), is_open=True, delivery_time_min=25
    )


def make_menu_item(restaurant, name='Biryani', price=100, is_available=True):
    return MenuItem.objects.create(
        restaurant=restaurant, name=name, price=Decimal(str(price)), is_available=is_available
    )


class OrderTotalAndCalculationTest(TestCase):
    def test_total_calculation_with_coupon_and_tip(self):
        customer = make_user('cust1', 'CUSTOMER')
        restaurant = make_restaurant()
        item1 = make_menu_item(restaurant, 'Dosa', 100)
        item2 = make_menu_item(restaurant, 'Vada', 50)

        # Coupon: 20% off, max 50
        Coupon.objects.create(
            code='SAVE20', discount_type='PERCENT', value=Decimal('20'),
            min_order=Decimal('100'), max_discount=Decimal('50'), is_active=True
        )

        client = APIClient()
        client.force_authenticate(user=customer)
        # Order: 2 Dosa (200) + 1 Vada (50) = 250 subtotal
        # Distance: 13.0418, 80.2341 to 13.0518, 80.2441 (~1.5 km)
        # delivery_fee = 20 + 6*1.5 = ~29
        # tax = 5% of 250 = 12.50, platform_fee = 5.00, tip = 20.00
        # discount = 20% of 250 = 50.00
        # total = 250 + delivery_fee + 12.50 + 5.00 + 20.00 - 50.00
        resp = client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Test St, T. Nagar',
            'phone': '9999999999',
            'dest_lat': 13.0518,
            'dest_lng': 80.2441,
            'coupon_code': 'SAVE20',
            'tip': 20,
            'payment_method': 'UPI',
            'items': [
                {'menu_item': item1.id, 'quantity': 2},
                {'menu_item': item2.id, 'quantity': 1},
            ]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        data = resp.data
        self.assertEqual(Decimal(str(data['subtotal'])), Decimal('250.00'))
        self.assertEqual(Decimal(str(data['discount'])), Decimal('50.00'))
        self.assertEqual(Decimal(str(data['tip'])), Decimal('20.00'))
        self.assertEqual(data['payment_status'], 'PAID')  # UPI marks PAID in test mode
        self.assertTrue(Decimal(str(data['delivery_fee'])) > Decimal('20.00'))


class DeliveryFeeFreeOver499Test(TestCase):
    def test_free_delivery_above_499(self):
        customer = make_user('cust_free', 'CUSTOMER')
        restaurant = make_restaurant()
        item = make_menu_item(restaurant, 'Special Thali', 500)

        client = APIClient()
        client.force_authenticate(user=customer)
        resp = client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Far away address',
            'phone': '9999999999',
            'dest_lat': 13.0800,
            'dest_lng': 80.2800,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Decimal(str(resp.data['delivery_fee'])), Decimal('0.00'))


class CouponRulesTest(TestCase):
    def test_first_order_only_coupon(self):
        customer = make_user('cust_first', 'CUSTOMER')
        restaurant = make_restaurant()
        item = make_menu_item(restaurant, 'Combo', 200)

        Coupon.objects.create(
            code='FIRST50', discount_type='PERCENT', value=Decimal('50'),
            min_order=Decimal('100'), first_order_only=True, is_active=True
        )

        client = APIClient()
        client.force_authenticate(user=customer)

        # Validate works on 1st order
        val_resp1 = client.post('/api/coupons/validate/', {'code': 'FIRST50', 'subtotal': 200}, format='json')
        self.assertEqual(val_resp1.status_code, 200)
        self.assertTrue(val_resp1.data['valid'])

        # Create first order
        client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Addr', 'phone': '1234567890',
            'dest_lat': 13.0418, 'dest_lng': 80.2341,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        # Validate rejected on 2nd order
        val_resp2 = client.post('/api/coupons/validate/', {'code': 'FIRST50', 'subtotal': 200}, format='json')
        self.assertEqual(val_resp2.status_code, 400)
        self.assertFalse(val_resp2.data['valid'])


class ReviewOnlyAfterDeliveredTest(TestCase):
    def test_review_blocked_before_delivered(self):
        customer = make_user('cust_rev', 'CUSTOMER')
        restaurant = make_restaurant()

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='Addr', phone='1234567890',
            dest_lat=13.04, dest_lng=80.23, status='OUT_FOR_DELIVERY'
        )

        client = APIClient()
        client.force_authenticate(user=customer)
        resp = client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 5,
            'comment': 'Amazing!'
        }, format='json')

        self.assertEqual(resp.status_code, 400)

        # Mark delivered
        order.status = 'DELIVERED'
        order.save()

        resp2 = client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 5,
            'comment': 'Amazing!'
        }, format='json')
        self.assertEqual(resp2.status_code, 201)


class ReorderAvailabilityTest(TestCase):
    def test_reorder_filters_unavailable_items(self):
        customer = make_user('cust_reorder', 'CUSTOMER')
        restaurant = make_restaurant()
        item1 = make_menu_item(restaurant, 'Available Dosa', 80, is_available=True)
        item2 = make_menu_item(restaurant, 'Sold Out Dosa', 90, is_available=False)

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='Addr', phone='1234567890',
            dest_lat=13.04, dest_lng=80.23, status='DELIVERED'
        )
        OrderItem.objects.create(order=order, menu_item=item1, quantity=2, price=80)
        OrderItem.objects.create(order=order, menu_item=item2, quantity=1, price=90)

        client = APIClient()
        client.force_authenticate(user=customer)
        resp = client.post(f'/api/orders/{order.id}/reorder/')
        self.assertEqual(resp.status_code, 200)
        items = resp.data['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['id'], item1.id)


class OfflineRiderCannotSeeOrdersTest(TestCase):
    def test_offline_rider_sees_empty_list(self):
        rider = make_user('rider_offline', 'DELIVERY')
        rider.profile.is_online = False
        rider.profile.save()

        client = APIClient()
        client.force_authenticate(user=rider)
        resp = client.get('/api/delivery/available/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['results']), 0)


class RolePermissionTest(TestCase):
    def setUp(self):
        self.customer = make_user('cust2', 'CUSTOMER')
        self.rider = make_user('rider2', 'DELIVERY')
        self.client = APIClient()

    def test_customer_cannot_access_delivery_endpoints(self):
        self.client.force_authenticate(user=self.customer)
        resp = self.client.get('/api/delivery/available/')
        self.assertEqual(resp.status_code, 403)

    def test_rider_cannot_create_order(self):
        restaurant = make_restaurant()
        item = make_menu_item(restaurant)
        self.client.force_authenticate(user=self.rider)
        resp = self.client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Addr', 'phone': '1234567890',
            'dest_lat': 13.0, 'dest_lng': 80.2,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')
        self.assertEqual(resp.status_code, 403)


class DoubleAcceptTest(TestCase):
    def test_two_riders_cannot_accept_same_order(self):
        customer = make_user('cust3', 'CUSTOMER')
        rider1 = make_user('rider3a', 'DELIVERY')
        rider2 = make_user('rider3b', 'DELIVERY')
        restaurant = make_restaurant()

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='A', phone='1234567890',
            dest_lat=13.0, dest_lng=80.2, total=100, status='READY'
        )

        client1 = APIClient()
        client1.force_authenticate(user=rider1)
        client2 = APIClient()
        client2.force_authenticate(user=rider2)

        resp1 = client1.post(f'/api/delivery/orders/{order.id}/accept/')
        resp2 = client2.post(f'/api/delivery/orders/{order.id}/accept/')

        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp2.status_code, 400)


class DeliveredTooFarTest(TestCase):
    def setUp(self):
        from django.test.utils import override_settings
        self.override = override_settings(DEBUG=False)
        self.override.enable()

    def tearDown(self):
        self.override.disable()

    def test_delivered_blocked_when_too_far(self):
        customer = make_user('cust5', 'CUSTOMER')
        rider = make_user('rider5', 'DELIVERY')
        restaurant = make_restaurant()

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='A', phone='1234567890',
            dest_lat=13.0, dest_lng=80.2, total=100,
            status='OUT_FOR_DELIVERY', delivery_partner=rider,
            partner_lat=12.0, partner_lng=79.0,  # far away
        )

        client = APIClient()
        client.force_authenticate(user=rider)
        resp = client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('away', resp.data['detail'])
