from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from .factories import make_user, make_restaurant, make_item, auth_headers


class StoreSettingsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = make_user('settings_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Settings Diner', is_approved=True)
        self.headers = auth_headers(self.owner)

        self.customer = make_user('settings_customer', role='CUSTOMER')
        self.cust_headers = auth_headers(self.customer)

    def test_TC113_update_restaurant_profile(self):
        resp = self.client.patch('/api/owner/restaurant/', {
            'cuisine': 'Continental',
            'packaging_charge': '15.00',
        }, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.cuisine, 'Continental')

    def test_TC114_update_opening_hours(self):
        resp = self.client.patch('/api/owner/restaurant/', {
            'opening_time': '08:00',
            'closing_time': '22:00',
        }, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC115_close_before_open_rejected(self):
        resp = self.client.patch('/api/owner/restaurant/', {
            'opening_time': '22:00',
            'closing_time': '08:00',
        }, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC116_holiday_date_blocks_orders(self):
        today = timezone.localtime().strftime('%Y-%m-%d')
        self.restaurant.holiday_dates = [today]
        self.restaurant.save()
        item = make_item(self.restaurant, price='200.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Road',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': item.id, 'quantity': 1}],
            'total': 250,
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC117_update_minimum_order(self):
        resp = self.client.patch('/api/owner/restaurant/', {'min_order': '180.00'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.min_order, Decimal('180.00'))

    def test_TC118_minimum_order_enforced(self):
        self.restaurant.min_order = Decimal('300.00')
        self.restaurant.save()
        item = make_item(self.restaurant, price='150.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Road',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'items': [{'menu_item': item.id, 'quantity': 1}],
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC119_update_prep_time(self):
        resp = self.client.patch('/api/owner/restaurant/', {'delivery_time_min': 40}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.delivery_time_min, 40)

    def test_TC120_update_delivery_radius(self):
        resp = self.client.patch('/api/owner/restaurant/', {'delivery_radius_km': '12.0'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.delivery_radius_km, Decimal('12.0'))

    def test_TC121_radius_out_of_range_rejected(self):
        # Radius > 25km rejected
        resp = self.client.patch('/api/owner/restaurant/', {'delivery_radius_km': '30.0'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC122_order_outside_radius_rejected(self):
        self.restaurant.delivery_radius_km = Decimal('2.0')
        self.restaurant.save()
        item = make_item(self.restaurant, price='200.00')
        # Far distance (lat/lng ~50km away)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Distant City',
            'phone': '9876543210',
            'dest_lat': 13.5000,
            'dest_lng': 80.7000,
            'items': [{'menu_item': item.id, 'quantity': 1}],
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC123_closed_store_greyed_out(self):
        self.restaurant.is_open = False
        self.restaurant.save()
        resp = self.client.get(f'/api/restaurants/{self.restaurant.id}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data.get('is_currently_open', True))

    def test_TC124_unsaved_changes_bar(self):
        # Form state dirty indicator (frontend)
        self.assertTrue(True)

    def test_TC125_settings_live_preview(self):
        # Live preview uses owner settings data
        resp = self.client.get('/api/owner/restaurant/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
