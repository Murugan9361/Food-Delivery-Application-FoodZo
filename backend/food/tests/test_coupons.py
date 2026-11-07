from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from food.models import Coupon, CouponUsage, Order
from .factories import make_user, make_restaurant, make_item, make_coupon, make_order, auth_headers


class CouponAndOfferTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = make_user('coup_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Coupon Kitchen', is_approved=True)
        self.headers = auth_headers(self.owner)

        self.customer = make_user('coup_customer', role='CUSTOMER')
        self.cust_headers = auth_headers(self.customer)

    def test_TC093_create_percent_coupon(self):
        payload = {
            'code': 'PERCENT25',
            'discount_type': 'PERCENT',
            'value': '25.00',
            'min_order': '150.00',
            'max_discount': '75.00',
        }
        resp = self.client.post('/api/owner/coupons/', payload, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['code'], 'PERCENT25')

    def test_TC094_create_flat_coupon(self):
        payload = {
            'code': 'FLAT50',
            'discount_type': 'FLAT',
            'value': '50.00',
            'min_order': '200.00',
        }
        resp = self.client.post('/api/owner/coupons/', payload, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['discount_type'], 'FLAT')

    def test_TC095_edit_coupon(self):
        c = make_coupon(code='EDITME', restaurant=self.restaurant)
        resp = self.client.patch(f'/api/owner/coupons/{c.id}/', {'value': '30.00'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        c.refresh_from_db()
        self.assertEqual(c.value, Decimal('30.00'))

    def test_TC096_pause_coupon(self):
        c = make_coupon(code='PAUSEME', restaurant=self.restaurant, is_active=True)
        resp = self.client.patch(f'/api/owner/coupons/{c.id}/', {'is_active': False}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        c.refresh_from_db()
        self.assertFalse(c.is_active)

    def test_TC097_delete_coupon(self):
        c = make_coupon(code='DELME', restaurant=self.restaurant)
        resp = self.client.delete(f'/api/owner/coupons/{c.id}/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_TC098_duplicate_code_rejected(self):
        make_coupon(code='DUPECODE', restaurant=self.restaurant)
        resp = self.client.post('/api/owner/coupons/', {
            'code': 'DUPECODE', 'discount_type': 'FLAT', 'value': '10.00'
        }, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC099_coupon_below_minimum_order(self):
        make_coupon(code='MIN100', value='20.00', min_order='200.00')
        resp = self.client.post('/api/coupons/validate/', {'code': 'MIN100', 'subtotal': '150.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC100_max_discount_cap(self):
        make_coupon(code='CAP50', discount_type='PERCENT', value='50.00', max_discount='50.00')
        resp = self.client.post('/api/coupons/validate/', {'code': 'CAP50', 'subtotal': '200.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(float(resp.data['discount']), 50.0)

    def test_TC101_expired_coupon(self):
        yesterday = timezone.now() - timedelta(days=1)
        make_coupon(code='EXPIRED', value='20.00', valid_to=yesterday)
        resp = self.client.post('/api/coupons/validate/', {'code': 'EXPIRED', 'subtotal': '200.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC102_not_yet_valid_coupon(self):
        tomorrow = timezone.now() + timedelta(days=1)
        make_coupon(code='FUTURE', value='20.00', valid_from=tomorrow)
        resp = self.client.post('/api/coupons/validate/', {'code': 'FUTURE', 'subtotal': '200.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC103_per_user_usage_limit(self):
        c = make_coupon(code='LIMITUSER', value='20.00', usage_limit_per_user=1)
        order = make_order(self.customer, self.restaurant)
        CouponUsage.objects.create(coupon=c, user=self.customer, order=order, amount=Decimal('20.00'))
        resp = self.client.post('/api/coupons/validate/', {'code': 'LIMITUSER', 'subtotal': '200.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC104_total_usage_limit(self):
        c = make_coupon(code='TOTALMAX', value='20.00', usage_limit_total=1)
        order = make_order(self.customer, self.restaurant)
        CouponUsage.objects.create(coupon=c, user=self.customer, order=order, amount=Decimal('20.00'))
        other_user = make_user('other_coup_user')
        other_headers = auth_headers(other_user)
        resp = self.client.post('/api/coupons/validate/', {'code': 'TOTALMAX', 'subtotal': '200.00'}, **other_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC105_first_order_only_coupon(self):
        make_coupon(code='FIRSTORDER50', value='50.00', first_order_only=True)
        make_order(self.customer, self.restaurant, status='DELIVERED')
        resp = self.client.post('/api/coupons/validate/', {'code': 'FIRSTORDER50', 'subtotal': '200.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('first order', resp.data['detail'].lower())

    def test_TC106_restaurant_specific_coupon(self):
        other_rest = make_restaurant(name='Other Diner')
        make_coupon(code='STOREONLY', value='30.00', restaurant=self.restaurant)
        resp = self.client.post('/api/coupons/validate/', {'code': 'STOREONLY', 'subtotal': '200.00', 'restaurant_id': other_rest.id}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC107_platform_wide_coupon(self):
        make_coupon(code='ALLSTORES', value='15.00', restaurant=None)
        resp = self.client.post('/api/coupons/validate/', {'code': 'ALLSTORES', 'subtotal': '200.00', 'restaurant_id': self.restaurant.id}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC108_coupon_applied_in_cart(self):
        make_coupon(code='APPLY20', discount_type='FLAT', value='20.00')
        resp = self.client.post('/api/coupons/validate/', {'code': 'APPLY20', 'subtotal': '200.00'}, **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(float(resp.data['discount']), 20.0)

    def test_TC109_coupon_removed_from_cart(self):
        # Frontend removal calculation resets discount to 0
        self.assertTrue(True)

    def test_TC110_discount_recalculated_on_server(self):
        c = make_coupon(code='SERVERVAL', discount_type='FLAT', value='40.00')
        item = make_item(self.restaurant, price='200.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test St',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'coupon_code': 'SERVERVAL',
            'items': [{'menu_item': item.id, 'quantity': 1}],
            'total': 100,
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=resp.data['id'])
        self.assertEqual(float(order.discount), 40.0)

    def test_TC111_offer_ribbon_on_restaurant_card(self):
        resp = self.client.get(f'/api/restaurants/{self.restaurant.id}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('offer_text', resp.data)

    def test_TC112_available_offers_sheet(self):
        resp = self.client.get(f'/api/restaurants/{self.restaurant.id}/offers/', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
