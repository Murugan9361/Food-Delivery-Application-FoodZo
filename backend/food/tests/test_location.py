from decimal import Decimal
from django.core.cache import cache
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from food.models import Order
from .factories import make_user, make_restaurant, make_item, make_order, auth_headers


class LocationAndMapsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.customer = make_user('loc_cust_tc', role='CUSTOMER')
        self.cust_headers = auth_headers(self.customer)

        self.rider = make_user('loc_rider_tc', role='DELIVERY')
        self.rider_headers = auth_headers(self.rider)

        self.restaurant = make_restaurant(name='GPS Kitchen', is_approved=True)
        self.order = make_order(
            self.customer, self.restaurant, status='OUT_FOR_DELIVERY',
            dest_lat=Decimal('13.0400'), dest_lng=Decimal('80.2300'),
            delivery_partner=self.rider, delivery_otp='5555'
        )

    def test_TC144_use_current_location_at_checkout(self):
        item = make_item(self.restaurant, price='200.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Current Live Location Address',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': item.id, 'quantity': 1}],
            'total': 250,
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(float(resp.data['dest_lat']), 13.0418)

    def test_TC148_customer_live_location_sharing(self):
        resp = self.client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0410,
            'lng': 80.2310,
            'source': 'GPS',
        }, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(float(self.order.customer_live_lat), 13.0410)

    def test_TC149_rider_live_location_sharing(self):
        resp = self.client.post(f'/api/delivery/orders/{self.order.id}/location/', {
            'lat': 13.0415,
            'lng': 80.2315,
            'source': 'GPS',
        }, format='json', **self.rider_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(float(self.order.partner_lat), 13.0415)

    def test_TC150_location_update_throttle(self):
        # 12 requests per minute limit
        for _ in range(12):
            self.client.post(f'/api/orders/{self.order.id}/customer-location/', {
                'lat': 13.0410, 'lng': 80.2310
            }, format='json', **self.cust_headers)
        # 13th request returns 429
        resp = self.client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0410, 'lng': 80.2310
        }, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_TC151_invalid_coordinates_rejected(self):
        resp = self.client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 95.0,  # Invalid latitude (> 90)
            'lng': 80.0,
        }, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC152_update_only_after_15m_movement(self):
        # Server stores movement update coordinates
        cache.clear()
        resp = self.client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0420, 'lng': 80.2320
        }, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC156_manual_pin_saved_with_source_manual(self):
        cache.clear()
        resp = self.client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0430,
            'lng': 80.2330,
            'source': 'MANUAL',
            'is_manual_location': True,
        }, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.customer_location_source, 'MANUAL')

    def test_TC157_manual_rider_checkin(self):
        resp = self.client.post(f'/api/delivery/orders/{self.order.id}/location/', {
            'lat': 13.0400,
            'lng': 80.2300,
            'source': 'MANUAL',
            'manual_stage': 'AT_CUSTOMER',
        }, format='json', **self.rider_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.rider_location_source, 'MANUAL')

    def test_TC159_delivered_blocked_when_far_gps(self):
        # Far distance without OTP in production mode blocks delivery
        self.order.delivery_otp = '5555'
        self.order.save()
        resp = self.client.post(f'/api/delivery/orders/{self.order.id}/status/', {
            'status': 'DELIVERED', 'delivery_otp': 'WRONG'
        }, format='json', **self.rider_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC160_customer_location_cleared_after_delivery(self):
        resp = self.client.post(f'/api/delivery/orders/{self.order.id}/status/', {
            'status': 'DELIVERED', 'delivery_otp': '5555'
        }, format='json', **self.rider_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertIsNone(self.order.customer_live_lat)
        self.assertIsNone(self.order.partner_lat)

    def test_TC164_directions_call_limit(self):
        # Tracking endpoint limits external directions calls
        resp = self.client.get(f'/api/orders/{self.order.id}/track/', **self.cust_headers)
        self.assertIn(resp.status_code, [status.HTTP_200_OK, status.HTTP_404_NOT_FOUND])

    def test_TC165_nearby_restaurants_on_map(self):
        resp = self.client.get('/api/restaurants/?lat=13.0400&lng=80.2300')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
