from decimal import Decimal
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from food.models import Coupon, CouponUsage, Order
from .factories import make_user, make_restaurant, make_item, make_coupon, make_order


class CouponTests(TestCase):
    def setUp(self):
        self.customer = make_user('coupon_diner', role='CUSTOMER')
        self.owner = make_user('coupon_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Coupon Cafe', is_approved=True)
        self.item = make_item(self.restaurant, name='Dosa', price='150.00')

        self.client = APIClient()
        self.client.force_authenticate(user=self.customer)

    def test_COUPON_01_percent_and_flat_discount(self):
        # 1. Percent discount
        c_pct = make_coupon(code='PCT20', discount_type='PERCENT', value='20.00', min_order='100.00')
        res_pct = self.client.post('/api/coupons/validate/', {'code': 'PCT20', 'subtotal': '200.00'})
        self.assertEqual(res_pct.status_code, 200)
        self.assertEqual(Decimal(str(res_pct.data['discount'])), Decimal('40.00'))

        # 2. Flat discount
        c_flat = make_coupon(code='FLAT50', discount_type='FLAT', value='50.00', min_order='100.00')
        res_flat = self.client.post('/api/coupons/validate/', {'code': 'FLAT50', 'subtotal': '200.00'})
        self.assertEqual(res_flat.status_code, 200)
        self.assertEqual(Decimal(str(res_flat.data['discount'])), Decimal('50.00'))

    def test_COUPON_02_max_discount_cap(self):
        # 50% off with max discount 80
        make_coupon(code='CAP80', discount_type='PERCENT', value='50.00', min_order='100.00', max_discount='80.00')
        resp = self.client.post('/api/coupons/validate/', {'code': 'CAP80', 'subtotal': '300.00'})
        self.assertEqual(resp.status_code, 200)
        # 50% of 300 is 150, but capped at 80
        self.assertEqual(Decimal(str(resp.data['discount'])), Decimal('80.00'))

    def test_COUPON_03_min_order_threshold(self):
        make_coupon(code='MIN300', discount_type='FLAT', value='50.00', min_order='300.00')
        resp = self.client.post('/api/coupons/validate/', {'code': 'MIN300', 'subtotal': '200.00'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Minimum order', resp.data['detail'])

    def test_COUPON_04_expired_not_yet_valid_and_paused(self):
        # Expired
        yesterday = timezone.now() - timedelta(days=1)
        make_coupon(code='EXPIRED', value='20.00', valid_to=yesterday)
        res_exp = self.client.post('/api/coupons/validate/', {'code': 'EXPIRED', 'subtotal': '200.00'})
        self.assertEqual(res_exp.status_code, 400)

        # Future
        tomorrow = timezone.now() + timedelta(days=1)
        make_coupon(code='FUTURE', value='20.00', valid_from=tomorrow)
        res_fut = self.client.post('/api/coupons/validate/', {'code': 'FUTURE', 'subtotal': '200.00'})
        self.assertEqual(res_fut.status_code, 400)

        # Paused (is_active=False)
        make_coupon(code='PAUSED', value='20.00', is_active=False)
        res_pau = self.client.post('/api/coupons/validate/', {'code': 'PAUSED', 'subtotal': '200.00'})
        self.assertEqual(res_pau.status_code, 400)

    def test_COUPON_05_per_user_and_total_limits(self):
        c = make_coupon(code='LIMIT1', value='30.00', usage_limit_per_user=1, usage_limit_total=2)

        # Record usage by this user
        order = make_order(self.customer, self.restaurant)
        CouponUsage.objects.create(coupon=c, user=self.customer, order=order, amount=Decimal('30.00'))

        # Second usage by same user fails
        resp = self.client.post('/api/coupons/validate/', {'code': 'LIMIT1', 'subtotal': '200.00'})
        self.assertEqual(resp.status_code, 400)
        self.assertTrue('limit' in resp.data['detail'].lower() or 'redeemed' in resp.data['detail'].lower())

    def test_COUPON_06_first_order_only(self):
        make_coupon(code='WELCOME50', value='50.00', first_order_only=True)

        # User has an existing delivered order
        Order.objects.create(
            user=self.customer, restaurant=self.restaurant, address='A', phone='1',
            dest_lat=13.04, dest_lng=80.23, status='DELIVERED', total=100
        )

        resp = self.client.post('/api/coupons/validate/', {'code': 'WELCOME50', 'subtotal': '200.00'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('first order', resp.data['detail'].lower())

    def test_COUPON_07_restaurant_specific_vs_platform_wide(self):
        other_rest = make_restaurant(name='Other Diner')
        make_coupon(code='CAFEONLY', value='25.00', restaurant=self.restaurant)

        # Validate with other restaurant -> fails
        res_other = self.client.post('/api/coupons/validate/', {
            'code': 'CAFEONLY', 'subtotal': '200.00', 'restaurant_id': other_rest.id
        })
        self.assertEqual(res_other.status_code, 400)

        # Validate with correct restaurant -> succeeds
        res_own = self.client.post('/api/coupons/validate/', {
            'code': 'CAFEONLY', 'subtotal': '200.00', 'restaurant_id': self.restaurant.id
        })
        self.assertEqual(res_own.status_code, 200)

    def test_COUPON_08_discount_recomputed_inside_order_creation(self):
        make_coupon(code='RECHECK20', discount_type='PERCENT', value='20.00', min_order='100.00')

        # Tampered client request passes discount: 999.00
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Addr',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'coupon_code': 'RECHECK20',
            'discount': '999.00',
            'items': [{'menu_item': self.item.id, 'quantity': 2}]  # 300.00
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        # Server recalculates 20% of 300 = 60.00
        self.assertEqual(Decimal(str(resp.data['discount'])), Decimal('60.00'))

    def test_COUPON_09_coupon_usage_recorded(self):
        make_coupon(code='RECORDED', discount_type='FLAT', value='25.00', min_order='100.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Addr',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'coupon_code': 'RECORDED',
            'items': [{'menu_item': self.item.id, 'quantity': 1}]
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(CouponUsage.objects.filter(coupon__code='RECORDED', user=self.customer).exists())

    def test_COUPON_10_owner_only_manages_own_coupons(self):
        owner_client = APIClient()
        owner_client.force_authenticate(user=self.owner)

        # Owner creates coupon
        res_create = owner_client.post('/api/owner/coupons/', {
            'code': 'MYCOUPON',
            'title': 'Owner Special',
            'discount_type': 'PERCENT',
            'value': 20,
            'min_order': 100,
        }, format='json')
        self.assertEqual(res_create.status_code, 201)
        coupon_id = res_create.data['id']

        # Foreign owner cannot edit it
        other_owner = make_user('other_owner', role='RESTAURANT_OWNER')
        make_restaurant(owner=other_owner, name='Foreign Place')
        other_client = APIClient()
        other_client.force_authenticate(user=other_owner)

        res_patch = other_client.patch(f'/api/owner/coupons/{coupon_id}/', {'value': 90})
        self.assertEqual(res_patch.status_code, 404)
